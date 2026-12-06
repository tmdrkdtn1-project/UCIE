"""Bounded, fail-closed adapters for the existing dependent collectors.

One local object per hourly cycle; quota reservation is always transactional
inside SharedCoreQuota, never inferred from this process's call counters.
"""
from pathlib import Path
from .shared_core_quota import SharedCoreQuota, DEPENDENT_LIMITS
from .public_discovery import DiscoveryError


class FollowupBudget:
    def __init__(self, root, quota):
        if (not isinstance(quota, SharedCoreQuota)
                or Path(root).resolve() != quota.root.resolve()):
            raise DiscoveryError("shared CORE root mismatch")
        self.quota = quota
        self.attempts = {role: 0 for role in ("STAGE13", "STAGE14", "STAGE15")}
        self.stopped = False
        self.document_attempts = 0

    def admitted(self, role):
        return not self.stopped and self.quota.dependent_admission(role)["admitted_preview"]

    def fetch(self, role, transport, url):
        if (self.stopped or role not in self.attempts
                or self.attempts[role] >= DEPENDENT_LIMITS[role]):
            raise DiscoveryError("dependent collector held")
        self.attempts[role] += 1
        try:
            return transport(url, core_quota=self.quota, core_role=role)
        except Exception:
            self.stopped = True
            raise

    def fetch_document(self, transport, url):
        # Approved official docs are a separate bounded non-CORE route.
        from .public_evidence_routes import DOC_ENDPOINTS
        if (self.stopped or self.document_attempts != 0
                or url not in {item[0] for item in DOC_ENDPOINTS.values()}):
            raise DiscoveryError("official document held")
        self.document_attempts += 1
        try:
            return transport(url)
        except Exception:
            self.stopped = True
            raise
