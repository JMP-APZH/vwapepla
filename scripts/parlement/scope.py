"""Which sources the weekly run rebuilds (JM, 28 Nov 2026).

The XIVth-XVIth legislatures are closed: their files never change and they are already online (loaded 7 Nov 2026).
The AN archive server cuts those big archives (every weekly run from 16 to 22 Nov 2026 failed on them), so the weekly
run downloads and rebuilds the current-term sources only; closed-legislature rows stay online as loaded.
A row belongs to a closed legislature when its source_id is a closed job: an-<dataset>-<14|15|16>[-liste].
"""
CLOSED_LEGS = ("14", "15", "16")
CURRENT_LEGS = ("17",)


def closed(source_id):
    """True for a job / source_id of a closed legislature (e.g. an-scrutins-14, an-scrutins-14-liste)."""
    return bool(source_id) and any(source_id.endswith(f"-{l}") or f"-{l}-" in source_id for l in CLOSED_LEGS)
