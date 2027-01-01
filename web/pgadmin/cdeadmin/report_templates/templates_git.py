##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Report templates in Git (docs/REPORTING.md RP-TPL-13, section 4: "an ERD ... Git").

The template file (``cdeadmin.report-template.v1``, no credential, no SQL) is committed to a managed repository next to the report store, one file per template named by the
template's id so a rename keeps its history. Everything is local, through the same allow-listed Git calls as Analytics jobs (no push, pull or clone here: publishing a
repository is a separate, deliberate act). Loading reads a commit back as a **new** work-in-progress template; it never overwrites one.
"""

from __future__ import annotations

from pathlib import Path

from ..bi_jobs import git_store
from ..bi_jobs.errors import BIJobError
from .store import ReportStoreError, ReportStoreNotFound

BRANCH = 'main'


class TemplateGit:
    def __init__(self, store, root):
        self.store, self.root = store, Path(root)

    @staticmethod
    def rel(template_id: str) -> str:
        return 'templates/%s.report-template.json' % template_id

    def _repo(self):
        try:
            return git_store.ensure_repository(self.root, BRANCH, create=True)
        except BIJobError as error:
            raise ReportStoreError('The templates repository is not available: %s' % error) from None

    def save(self, user_id, template_id: str, author: str | None) -> dict:
        found = self.store.get(template_id)
        _name, text = self.store.export(template_id)
        try:
            out = git_store.commit_file(self._repo(), self.rel(template_id), text.encode('utf-8'), subject='Template %s (%s, version %d)' % (found['name'], found['status'], found['version']),
                                        trailers={'Template-Id': template_id, 'Template-Status': found['status'], 'Template-Version': found['version'], 'Saved-By': user_id},
                                        author=author or 'ScratchBird Studio')
        except BIJobError as error:
            raise ReportStoreError('Saving to Git failed: %s' % error) from None
        return out

    def history(self, template_id: str) -> list[dict]:
        self.store.get(template_id)
        if not (self.root / '.git').exists():
            return []
        return [{'commit': h['commit'], 'at': h['at'], 'author': h['author'], 'subject': h['subject']} for h in git_store.history(self._repo(), self.rel(template_id))]

    def load(self, user_id, template_id: str, commit: str, name: str | None) -> dict:
        """A commit of the template read back as a new WIP template owned by the caller (checked exactly like an import)."""
        self.store.get(template_id)
        try:
            data = git_store.read_at(self._repo(), self.rel(template_id), commit)
        except BIJobError as error:
            raise ReportStoreNotFound('That commit did not change this template.') from None
        return self.store.import_text(user_id, data.decode('utf-8', 'replace'), name)
