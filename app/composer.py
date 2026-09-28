"""Composer: LLM first (bounded by a deadline), validated, repaired once, with a deterministic
template fallback. Results are cached by a hash of the exact fact sheet + prompt version, so
identical inputs always produce identical output, and background 'precompose' work started
when context arrives is reused at tick time."""

from __future__ import annotations

import asyncio
import json
import logging
import time

from .facts import fact_hash
from .llm import LLMClient, LLMError
from .playbooks import CTA_TYPES, playbook_for
from .prompts import PROMPT_VERSION, SYSTEM_COMPOSE, SYSTEM_REPLY, build_compose_user, build_repair, build_reply_user
from .templates import compose_template, has_template
from .validator import sanitize, validate

log = logging.getLogger("vera.composer")
CACHE_MAX = 5000


def _norm_cta(cta, default: str) -> str:
    cta = str(cta or "").strip().lower()
    if cta in CTA_TYPES:
        return cta
    if "slot" in cta or "choice" in cta:
        return "multi_choice_slot"
    if "confirm" in cta:
        return "binary_confirm_cancel"
    if "yes" in cta or "binary" in cta:
        return "binary_yes_no"
    if "open" in cta:
        return "open_ended"
    return default


class Composer:
    def __init__(self, settings, llm: LLMClient):
        self.s = settings
        self.llm = llm
        self.cache: dict[str, dict] = {}
        self.inflight: dict[str, asyncio.Task] = {}
        self.stats = {"llm_ok": 0, "llm_repaired": 0, "llm_rejected": 0, "template": 0, "template_timeout": 0}

    # ------------------------------------------------------------------ public
    def template(self, fs: dict) -> dict:
        out = compose_template(fs)
        out["body"] = sanitize(out["body"])
        out.update({"model": "template", "prompt_version": PROMPT_VERSION})
        return out

    def _use_llm(self, fs: dict) -> bool:
        """LLM_COMPOSE=unknown keeps hand-written templates for the kinds they cover (they score higher)
        and spends the LLM only on kinds that would otherwise get the generic template."""
        return self.llm.enabled and not (self.s.llm_compose == "unknown" and has_template(fs))

    def prefetch(self, fs: dict) -> None:
        """Start an LLM composition in the background (called when context arrives)."""
        if not self._use_llm(fs):
            return
        key = fact_hash(fs, PROMPT_VERSION)
        if key in self.cache or key in self.inflight:
            return
        self.inflight[key] = asyncio.get_running_loop().create_task(self._run(fs, key))

    async def compose(self, fs: dict, deadline: float) -> dict:
        tmpl = self.template(fs)
        if not self._use_llm(fs):
            self.stats["template"] += 1
            return tmpl
        key = fact_hash(fs, PROMPT_VERSION)
        if key in self.cache:
            return dict(self.cache[key])
        task = self.inflight.get(key)
        if task is None:
            task = asyncio.get_running_loop().create_task(self._run(fs, key))
            self.inflight[key] = task
        remaining = deadline - time.monotonic()
        if remaining <= 0.05:
            self.stats["template_timeout"] += 1
            return {**tmpl, "source": "template_budget"}
        try:
            res = await asyncio.wait_for(asyncio.shield(task), remaining)
        except asyncio.TimeoutError:
            self.stats["template_timeout"] += 1
            return {**tmpl, "source": "template_timeout"}  # LLM keeps running; result cached for reuse
        except Exception:
            log.exception("compose task failed")
            res = None
        if res is None:
            self.stats["template"] += 1
            return tmpl
        return dict(res)

    async def reply(self, fs: dict, history: list[dict], message: str, intent: str, reply_lang: str,
                    next_step: str | None, prior_bodies: tuple[str, ...], deadline: float) -> dict | None:
        """LLM reply for open-ended turns. Returns None when the LLM is off/slow/invalid."""
        if not self.llm.enabled:
            return None
        extra = tuple(t.get("text", "") for t in history) + (message,)
        key = fact_hash(fs, PROMPT_VERSION, json.dumps([history, message, intent, reply_lang, next_step],
                                                       ensure_ascii=False, sort_keys=True))
        if key in self.cache:
            return dict(self.cache[key])
        user = build_reply_user(fs, history, message, intent, reply_lang, next_step)
        remaining = deadline - time.monotonic()
        if remaining < 1.0:
            return None
        try:
            res = await asyncio.wait_for(
                self._generate(SYSTEM_REPLY, user, fs, extra, prior_bodies, expect_salutation=False,
                               default_cta="open_ended"), remaining)
        except (asyncio.TimeoutError, Exception):
            return None
        if res:
            self._remember(key, res)
        return res

    # ------------------------------------------------------------------ internals
    async def _run(self, fs: dict, key: str) -> dict | None:
        try:
            pb = playbook_for(fs.get("meta", {}).get("kind"), "customer" if "customer" in fs else "merchant")
            res = await self._generate(SYSTEM_COMPOSE, build_compose_user(fs, pb), fs, (), (),
                                       expect_salutation=fs.get("directives", {}).get("send_as") == "vera",
                                       default_cta=pb.cta)
            if res:
                self._remember(key, res)
            return res
        finally:
            self.inflight.pop(key, None)

    def _remember(self, key: str, res: dict) -> None:
        if len(self.cache) >= CACHE_MAX:
            for k in list(self.cache)[: CACHE_MAX // 10]:
                self.cache.pop(k, None)
        self.cache[key] = res

    def _normalize(self, raw: dict, default_cta: str, model: str) -> dict:
        return {
            "body": sanitize(str(raw.get("body", ""))),
            "cta": _norm_cta(raw.get("cta"), default_cta),
            "rationale": str(raw.get("rationale") or "").strip()[:400] or "Composed from the fact sheet.",
            "next_step": str(raw.get("next_step") or "").strip()[:120],
            "source": "llm",
            "model": model,
            "prompt_version": PROMPT_VERSION,
        }

    async def _generate(self, system: str, user: str, fs: dict, extra: tuple, prior: tuple,
                        expect_salutation: bool, default_cta: str) -> dict | None:
        models = [m for m in dict.fromkeys([self.s.composer_model, self.s.fallback_model]) if m]
        for model in models:
            messages = [{"role": "user", "content": user}]
            try:
                raw = await self.llm.complete_json(system, messages, model, self.s.llm_timeout_s)
            except LLMError as e:
                log.warning("llm call failed model=%s err=%s", model, e)
                continue  # try the fallback model
            out = self._normalize(raw, default_cta, model)
            hard, soft = validate(out["body"], fs, extra_texts=extra, prior_bodies=prior,
                                  expect_salutation=expect_salutation)
            if not hard and not soft:
                self.stats["llm_ok"] += 1
                return out
            # one repair round with the same model
            messages += [{"role": "assistant", "content": json.dumps(raw, ensure_ascii=False)},
                         {"role": "user", "content": build_repair(out["body"], hard + soft)}]
            try:
                raw2 = await self.llm.complete_json(system, messages, model, self.s.llm_timeout_s)
            except LLMError as e:
                log.warning("llm repair failed model=%s err=%s", model, e)
                self.stats["llm_rejected"] += 1
                return None
            out2 = self._normalize(raw2, default_cta, model)
            hard2, soft2 = validate(out2["body"], fs, extra_texts=extra, prior_bodies=prior,
                                    expect_salutation=expect_salutation)
            if not hard2:
                self.stats["llm_repaired"] += 1
                out2["warnings"] = soft2
                return out2
            log.info("llm output rejected after repair: %s", hard2)
            self.stats["llm_rejected"] += 1
            return None
        return None
