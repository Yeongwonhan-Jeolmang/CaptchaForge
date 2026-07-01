"""
Session management for CaptchaForge.

A ``SessionManager`` issues and verifies captcha sessions.  Each session
stores the correct answer, expiry timestamp, attempt counter, and usage flag
so captchas are both time-limited and single-use.

Thread-safety is achieved via a ``threading.Lock``.  For multi-process
deployments, replace the in-memory store with Redis or a database.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from captcha_forge.core.base import Difficulty


@dataclass
class Session:
    """A single captcha session record.

    Attributes:
        session_id:   Unique identifier (UUID v4 string).
        captcha_id:   ID of the :class:`~captcha_forge.core.base.CaptchaResult`
                      this session tracks.
        answer:       The correct answer (normalised to uppercase).
        captcha_type: Type tag for reporting (``"text"``, ``"math"``, etc.).
        difficulty:   Difficulty level of the captcha.
        created_at:   Unix timestamp (float) when the session was created.
        expires_at:   Unix timestamp after which verification fails.
        attempts:     Number of verification attempts made so far.
        max_attempts: Maximum allowed attempts before the session is locked.
        verified:     ``True`` once the session has been successfully verified.
        used:         ``True`` after the session has been consumed (verified or
                      exhausted).
    """

    session_id: str
    captcha_id: str
    answer: str
    captcha_type: str
    difficulty: Difficulty
    created_at: float
    expires_at: float
    attempts: int = 0
    max_attempts: int = 3
    verified: bool = False
    used: bool = False

    # ------------------------------------------------------------------ #
    # Computed properties
    # ------------------------------------------------------------------ #

    @property
    def is_expired(self) -> bool:
        """Return ``True`` if the session TTL has elapsed."""
        return time.time() > self.expires_at

    @property
    def is_locked(self) -> bool:
        """Return ``True`` if the attempt limit has been reached."""
        return self.attempts >= self.max_attempts

    @property
    def is_active(self) -> bool:
        """Return ``True`` if the session can still be used for verification."""
        return not self.used and not self.is_expired and not self.is_locked

    def remaining_seconds(self) -> float:
        """Seconds until expiry (negative when already expired)."""
        return self.expires_at - time.time()

    def to_dict(self) -> dict:
        """Serialise to a JSON-safe dict (answer is redacted)."""
        return {
            "session_id": self.session_id,
            "captcha_id": self.captcha_id,
            "captcha_type": self.captcha_type,
            "difficulty": self.difficulty.value,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "verified": self.verified,
            "used": self.used,
            "is_expired": self.is_expired,
            "is_locked": self.is_locked,
            "remaining_seconds": max(0.0, self.remaining_seconds()),
        }


@dataclass
class VerifyResult:
    """Result of a :meth:`SessionManager.verify` call.

    Attributes:
        success:         ``True`` when the answer matched and the session is valid.
        session_id:      The session that was evaluated.
        attempts_left:   Remaining attempts after this call.
        message:         Human-readable status message.
        code:            Machine-readable status code.
    """

    success: bool
    session_id: str
    attempts_left: int
    message: str
    code: str

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "session_id": self.session_id,
            "attempts_left": self.attempts_left,
            "message": self.message,
            "code": self.code,
        }


class SessionManager:
    """Thread-safe in-memory session store for captcha verification.

    Example::

        from captcha_forge import TextCaptcha, SessionManager
        from captcha_forge.core.base import Difficulty

        gen = TextCaptcha()
        manager = SessionManager(default_ttl=120)

        result = gen.generate(difficulty=Difficulty.MEDIUM)
        session_id = manager.create(result)

        verify = manager.verify(session_id, user_input)
        print(verify.success)
    """

    def __init__(self, default_ttl: int = 300, max_attempts: int = 3) -> None:
        """Initialise the session store.

        Args:
            default_ttl:  Default time-to-live in seconds for new sessions.
            max_attempts: Maximum verification attempts allowed per session.
        """
        self._default_ttl = default_ttl
        self._max_attempts = max_attempts
        self._store: Dict[str, Session] = {}
        self._lock = threading.Lock()
        self._stats: Dict[str, int] = {
            "created": 0,
            "verified": 0,
            "failed": 0,
            "expired": 0,
            "locked": 0,
        }

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def create(
        self,
        result,  # CaptchaResult
        ttl: Optional[int] = None,
    ) -> str:
        """Create a new session for a captcha result.

        Args:
            result: A :class:`~captcha_forge.core.base.CaptchaResult` instance.
            ttl:    Session lifetime in seconds; uses *default_ttl* when omitted.

        Returns:
            The newly created ``session_id`` string.
        """
        ttl = ttl if ttl is not None else self._default_ttl
        now = time.time()
        session = Session(
            session_id=str(uuid.uuid4()),
            captcha_id=result.captcha_id,
            answer=result.answer.upper().strip(),
            captcha_type=result.captcha_type,
            difficulty=result.difficulty,
            created_at=now,
            expires_at=now + ttl,
            max_attempts=self._max_attempts,
        )
        with self._lock:
            self._store[session.session_id] = session
            self._stats["created"] += 1
        self._auto_purge()
        return session.session_id

    def verify(self, session_id: str, user_answer: str) -> VerifyResult:
        """Verify a user-supplied answer against an active session.

        The answer comparison is case-insensitive and strips leading/trailing
        whitespace.  A session is marked ``used`` as soon as it is verified
        successfully *or* when the attempt limit is reached.

        Args:
            session_id:  The session identifier returned by :meth:`create`.
            user_answer: The answer provided by the user.

        Returns:
            A :class:`VerifyResult` describing the outcome.
        """
        normalised = user_answer.upper().strip()

        with self._lock:
            session = self._store.get(session_id)

            if session is None:
                return VerifyResult(
                    success=False,
                    session_id=session_id,
                    attempts_left=0,
                    message="Session not found.",
                    code="NOT_FOUND",
                )

            if session.used:
                return VerifyResult(
                    success=False,
                    session_id=session_id,
                    attempts_left=0,
                    message="Session already consumed.",
                    code="ALREADY_USED",
                )

            if session.is_expired:
                session.used = True
                self._stats["expired"] += 1
                return VerifyResult(
                    success=False,
                    session_id=session_id,
                    attempts_left=0,
                    message="Session expired.",
                    code="EXPIRED",
                )

            if session.is_locked:
                session.used = True
                return VerifyResult(
                    success=False,
                    session_id=session_id,
                    attempts_left=0,
                    message="Session locked — too many attempts.",
                    code="LOCKED",
                )

            session.attempts += 1
            attempts_left = session.max_attempts - session.attempts

            if normalised == session.answer:
                session.verified = True
                session.used = True
                self._stats["verified"] += 1
                return VerifyResult(
                    success=True,
                    session_id=session_id,
                    attempts_left=attempts_left,
                    message="Captcha verified successfully.",
                    code="OK",
                )
            else:
                self._stats["failed"] += 1
                if session.is_locked:
                    session.used = True
                    self._stats["locked"] += 1
                    return VerifyResult(
                        success=False,
                        session_id=session_id,
                        attempts_left=0,
                        message="Incorrect — session locked after too many attempts.",
                        code="LOCKED",
                    )
                return VerifyResult(
                    success=False,
                    session_id=session_id,
                    attempts_left=attempts_left,
                    message=f"Incorrect answer. {attempts_left} attempt(s) remaining.",
                    code="WRONG",
                )

    def get(self, session_id: str) -> Optional[Session]:
        """Retrieve a session record without verifying it."""
        with self._lock:
            return self._store.get(session_id)

    def invalidate(self, session_id: str) -> bool:
        """Manually invalidate (consume) a session.

        Returns:
            ``True`` if the session existed, ``False`` otherwise.
        """
        with self._lock:
            session = self._store.get(session_id)
            if session is None:
                return False
            session.used = True
            return True

    def purge_expired(self) -> int:
        """Remove all expired or used sessions from memory.

        Returns:
            The number of sessions removed.
        """
        with self._lock:
            before = len(self._store)
            self._store = {
                sid: s for sid, s in self._store.items() if s.is_active
            }
            return before - len(self._store)

    def stats(self) -> dict:
        """Return a copy of the lifetime statistics dictionary."""
        with self._lock:
            active = sum(1 for s in self._store.values() if s.is_active)
            return {**self._stats, "active_sessions": active, "total_sessions": len(self._store)}

    def list_sessions(self, include_used: bool = False) -> List[dict]:
        """Return a list of session dicts (answers redacted)."""
        with self._lock:
            return [
                s.to_dict()
                for s in self._store.values()
                if include_used or s.is_active
            ]

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    def _auto_purge(self) -> None:
        """Probabilistically purge expired sessions to keep memory bounded."""
        import random
        if random.random() < 0.1:  # 10 % chance on each create
            self.purge_expired()
