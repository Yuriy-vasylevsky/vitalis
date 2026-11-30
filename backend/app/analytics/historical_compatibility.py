"""Explicit compatibility for the audited, unchanged 0.2.0 fixture mathematics.

Unknown bundles still require their archived runtime. Every compatible replay is
recomputed and fully reconciled; this does not approve arbitrary legacy code.
"""

AUDITED_LEGACY_BUNDLES={
    'vitalis-relative-wellness-0.2.0':frozenset({
        '301f3fe8a1aff1fda7aefb465504bfab9b4dc363de07b3b9de25ecad327db8f5',
    }),
}


def compatible_archive(version,bundle_hash):
    return bundle_hash in AUDITED_LEGACY_BUNDLES.get(version,())
