"""Vera message engine — magicpin AI Challenge submission.

Layout (see CLAUDE.md for the full map):
    store       versioned context store + SQLite write-through
    resolver    joins trigger -> merchant -> category -> customer
    facts       builds the FactSheet (the grounding layer)
    selector    decides what to send on /v1/tick (restraint rules)
    composer    LLM composition with validation + deterministic fallback
    templates   deterministic, grounded message per trigger kind
    classifier  reply intent detection (auto-reply, opt-out, commit, ...)
    replies     multi-turn reply engine
    service     endpoint logic, framework-agnostic
    main        FastAPI app (production)
    server_stdlib  zero-dependency HTTP server (fallback / tests)
"""

__version__ = "1.0.0"
