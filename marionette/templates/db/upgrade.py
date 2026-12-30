#!/usr/bin/env python3
"""Marionette by Hesham Elmahdy (github.com/heshamfm): bring an installation on the database up to this release.

An installation keeps copies of the programs in F/tools/ and its memory in F/db/marionette.db. A new release fixes
defects in both: the programs, and sometimes data the old programs left wrong. This program brings an installation
up to the release it ships with, without losing anything and without overwriting anything the owner changed:

  --check   says what would change, file by file and in the data, and changes nothing;
  --apply   takes a full copy first (database and programs) into F/archive/upgrade_<from>_to_<to>_<time>/, then:
            replaces every program file that is exactly a published copy (never one the owner changed: the new
            version is put beside it as <name>.new-<version> and named in the report), brings the permission and
            type tables up to the new seed (adds, never removes or changes), applies the data fixes of each release
            in order, and records the release in the database (meta "marionette_version"), state.json and runs.log;
  --undo    puts the database and the programs back from the latest copy; the database as it was is moved aside,
            never deleted, and the report says how many changes were recorded after the upgrade.

It refuses while a run is writing (the lock), and never deletes a file: the folder may forbid it.
Run from the followup folder (F) with the copy that came with the skill:
    python3 tools/db_install/upgrade.py --followup . --check
    python3 tools/db_install/upgrade.py --followup . --apply
    python3 tools/db_install/upgrade.py --followup . --undo
Output is JSON. Exit code 0 when done or nothing to do, 2 when refused.
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mdb  # noqa: E402  (the NEW door, from the skill's folder)

PROGRAMS = ('mdb.py', 'mrun.py', 'schema_v0.1.sql', 'seed_v0.1.py', 'migrate.py', 'upgrade.py', 'drive_files.py')
DOORS = ('brief.py', 'run_gate.py', 'build_status.py')
GUIDE = ('db_usage.md',)
MANIFEST = '.marionette_manifest.json'
LOCK_MINUTES = 30

# sha256 of every program file as published, by release, so an untouched copy can be told from one the owner changed
PUBLISHED = {
    '1.5': {
        'mdb.py': '07a6fa19823e07758138f309bb2f963bc41cd5932bd87a2281b1477f41911578',
        'mrun.py': 'b05b289eb4b21a66adc9658bd6a4662dbc370653baea4e693bcb45cb3da6bf07',
        'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
        'seed_v0.1.py': '6c6711bc255d6f14ddbb53da722a2bf4b0d0591d9f254d03fecdeb6335ceb9d5',
        'migrate.py': 'bc7297a72d96495da8370ff4c2743485648647c6ae55b473414f8da6437381d8',
        'db_usage.md': '33ca2a1a2e0e3bf99ea02026334adc4e2f88cccbba36a5ece6eb45056f3dbdac',
        'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
        'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
        'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
    },
}
PUBLISHED['1.6'] = dict(PUBLISHED['1.5'], **{
    'mrun.py': '1e1efac985744ef70b681083c0b9a6e5f6efef904d6e7e0a6807d393e4d31473'})
PUBLISHED['1.7'] = {
    'mdb.py': '3ee2997a038b7c41214120e6e9bf4448ea8e0575350f0a8a2d7e33607cea78c8',
    'mrun.py': '4288075e08c6b22deb075e6c9c0d755a8840b83ac6444603dda55e696ee244e7',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': '4cead3b55fa55dab473215d104108d627be9512b95e88668e04451b09cd2cceb',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': '72cb78f4bf7ecd127c8bbae5e19889967dc581f95fdbccb12cbac64d81239189',
    'db_usage.md': '0ce64ccb8135f470d9f9bdc0ed3d0bec3e535f051eaab4c3811a56f88a09e895',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
PUBLISHED['1.8'] = {
    'mdb.py': '549678019d4fbfc0b4af925d7745432d0942aca3d926b74dde58759f35a3138a',
    'mrun.py': '843ff78242a0d1c6a342c718f8fe053f6be6c628127b091324fcd35d9b2a04c8',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'd4b9b1c684f0246ff92c8144dd02d1cf4e61c53775b2592c2b2f7bdfbf143614',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': '28ae809175ded4bfba2725ce7efd86e1778795ba038b79167e0564d1b5202c5a',
    'db_usage.md': 'e41801c73e1bc2838d9e135f2d901d1ddd152daad7ec69d9a5d41a2ad5e0a5db',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
PUBLISHED['1.8.1'] = {
    'mdb.py': 'd7a71dec8318c66f3e88da104890a1e42e83004c3c699e0083022726c90a5a63',
    'mrun.py': '66480da70138d9c03c5ae838a02234e99d15b95db1622d922b0edea187315426',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'd4b9b1c684f0246ff92c8144dd02d1cf4e61c53775b2592c2b2f7bdfbf143614',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': 'aeb7e9081c177a5a075285943e53d540aefdc211710dd43b524056eb7ae8d334',
    'db_usage.md': '043ac98f5bfa7f50a1af9df85e28244f8245c6403e41ebd2351994c2e48565ce',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
# A trial of 1.8.2 ran in the first owner's installation before it was published (the optional remark and the files
# named in items). Its files are known, so the upgrade replaces them like any published copy. Not a release: it is
# not in RELEASES and no installation is ever read as being on it.
PUBLISHED['1.8.2-trial'] = {
    'mrun.py': '02212a4a1b0501cf77f5da4fcce5a526580a240193cf31167de0ec8aeb160c44',
    'db_usage.md': '56bc24aa22bf073b246858f78029ee37b42e57dc4e32a374165e84c952acc440',
    'drive_files.py': '9fa626b2ff393aa72db1c56f55a989db07d89fab5ee4055b152533bf25fbcb6f',
}
PUBLISHED['1.8.2'] = {
    'mdb.py': '1ad2df9782d017333b0aeb4a6bebb8c623ac02445ff7eceb91b48b9c15a42c17',
    'mrun.py': '75dfaf60f7e5d828eb2305969b9a196a419edcaa66ece2c14567a1d17272cb67',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'f511b3d6e6bf15d012826081a2497b4fcbd681f83947ebedcca56836f82415d0',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': '68af9d6d2273864f486985849f00e5ec1be1fae54e93e68b284effaf3027fdb7',
    'drive_files.py': '5da71a827a19397e76b591eb4cb5e63c019cf70381fc97cad126afcd49ce33fb',
    'db_usage.md': '29a502a2d3278491ea45e72a1e5cf97cd92fcf160aa594766c3962f0bb87bd27',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
PUBLISHED['1.8.3'] = {
    'mdb.py': '48f80528d42d4a703dfbaa5652d146c7350bf1b28bbf3bc6ef58237d6baec7c8',
    'mrun.py': 'b2ca2369359a32259aeef442bfeebeb166e83ed4e654b9c25521c2d11bd093d3',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'f511b3d6e6bf15d012826081a2497b4fcbd681f83947ebedcca56836f82415d0',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': '7f946aba7efc7a16aaa11646f81ad4dee45c7b133a6ed188e38375673f5df853',
    'drive_files.py': '5da71a827a19397e76b591eb4cb5e63c019cf70381fc97cad126afcd49ce33fb',
    'db_usage.md': '1935ca898bdb3f02ecab58450d271817c75434266d76782a884a91af09047190',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
PUBLISHED['1.9'] = {
    'mdb.py': 'dda036bfa6f53d5e0426ea53211bdf4e052ecf81abe8d8d75693d09f41b1a730',
    'mrun.py': '2996e7d508fc5af784981716bf62fad3e618701fb67b2be4d171c0da7cd07002',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'ccd58ba169f14478548300d6b25659b6d94ddf9750550e75f4a448d381a60d9b',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': 'c140e40500f04b088139d7d2910b57c6dfd373f636780bad1bf7effed70c5a6a',
    'drive_files.py': '5da71a827a19397e76b591eb4cb5e63c019cf70381fc97cad126afcd49ce33fb',
    'db_usage.md': '3256684a0fc4c5c843216b0d9f2a77933f4c92aed447622d2c5cdbcab7c56f6b',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
PUBLISHED['1.9.1'] = {
    'mdb.py': '9bc79f3fd086b2b1131c5dc00dc4185eaa1e3e7c0e19f4715b227e47c32f556c',
    'mrun.py': 'e9415d09468b93a1046a0c92382a0f756ccf6c0bd36c07e1408b835059974e91',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'ccd58ba169f14478548300d6b25659b6d94ddf9750550e75f4a448d381a60d9b',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': 'c7a74010f2690426a6693dee0f93dc6108ca5fbbec08e6f97279c68ca9fcba9c',
    'drive_files.py': '5da71a827a19397e76b591eb4cb5e63c019cf70381fc97cad126afcd49ce33fb',
    'db_usage.md': 'edcd50e4e1820edeebfcb5e1f22c0d7081b1a648085a2af44e95b6cd3a944fc1',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
PUBLISHED['1.9.2'] = {
    'mdb.py': '26f5c2187c74eb60ad9e442d423e909ff64b820ad0281896ad24e399690cfad2',
    'mrun.py': '85fef4d1019b57a078e86f21777c3fd11a70e3a9eae34b1e6bbe68188261465b',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'c089ff7dbfa181e98f3f914a9fd4faa8bcd70d5b10e70fd9a80aa3f9a22285b7',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': '2ca4a52467ede551e2b9834a59b5735e4fd412a53e2c50147bc99c72b3089621',
    'drive_files.py': '5da71a827a19397e76b591eb4cb5e63c019cf70381fc97cad126afcd49ce33fb',
    'db_usage.md': 'f739aeb88413611c8e3873f0f58ba3d8f917d79a8de90dfea0c6039c50fa0c2e',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
PUBLISHED['1.9.3'] = {
    'mdb.py': 'efc9f7ea942470ca767b3a03508886ef66148c997652f458dd2a018b2dfeaf4b',
    'mrun.py': '5ab75d7e795331574fb93012f07a15bf52a03a6fd4a368f23c4f793198483220',
    'schema_v0.1.sql': '467ac65fec46daad9918301652fec374d34173d9440b660c3921492cf01d4ec0',
    'seed_v0.1.py': 'c089ff7dbfa181e98f3f914a9fd4faa8bcd70d5b10e70fd9a80aa3f9a22285b7',
    'migrate.py': '8c3fd0aa749a8d874306ba9056daa00f17ab589c8ce67265f5da4ebf98d311d2',
    'upgrade.py': 'f0ab9d388db6ee3899637fd06610f1c33ef7dcec11e0f04c8d2c3bcc90584653',
    'drive_files.py': '5da71a827a19397e76b591eb4cb5e63c019cf70381fc97cad126afcd49ce33fb',
    'db_usage.md': '1a51d463c1d9dbdbbf0d828ad86d6bc1533ce5cb661b6c9f5ff2164b6dc1b718',
    'brief.py': 'adfa4519e75e39babd15a4c1c7dc3224deec8ca042437af8d61ae5d95feefa2d',
    'run_gate.py': '1c1710fd6f57778e6e1e62571685d4e927d7951863ace32accaead84a797947a',
    'build_status.py': '09bd0fcc3146cc214d7290881af38242436e2e33abcf937bcc6887a00a23d93f',
}
RELEASES = ('1.5', '1.6', '1.7', '1.8', '1.8.1', '1.8.2', '1.8.3', '1.9', '1.9.1', '1.9.2', '1.9.3', '1.9.4')   # in order; the data fixes of each release after the installed one are applied


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


CORE = ('mdb.py', 'mrun.py', 'seed_v0.1.py', 'schema_v0.1.sql')   # one set: never mixed across releases


def source_of(name):
    # in the skill's folder (or tools/db_install/) the doors sit in doors/; in an installed tools/ beside the rest
    d = os.path.join(HERE, 'doors', name)
    return d if name in DOORS and os.path.exists(d) else os.path.join(HERE, name)


def now_text(tz):
    return mdb.local_now(tz)[:16]


class Upgrade:
    def __init__(self, followup):
        self.F = os.path.abspath(followup)
        self.tools = os.path.join(self.F, 'tools')
        self.db = os.path.join(self.F, 'db', 'marionette.db')
        if not os.path.exists(os.path.join(self.tools, 'db_usage.md')) or not os.path.exists(self.db):
            raise mdb.Refused('this installation keeps its memory in files; move it to the database first '
                              '(the skill, "Moving an installation to the database")')
        c = sqlite3.connect(f'file:{self.db}?mode=ro', uri=True)
        c.row_factory = sqlite3.Row
        meta = {r['key']: r['value'] for r in c.execute('SELECT key, value FROM meta')}
        self.tz = meta.get('timezone', 'UTC')
        self.installed = meta.get('marionette_version') or self.guess_version()
        self.target = mdb.VERSION
        self.conn_ro = c

    def guess_version(self):
        """Before 1.7 the release was not recorded in the database. The installed run-time layer tells it best (a
        skill update may have replaced it after the move); else state.json, which records the release of the move."""
        p = os.path.join(self.tools, 'mrun.py')
        if os.path.exists(p):
            h = sha(p)
            for v in reversed(RELEASES):
                if PUBLISHED.get(v, {}).get('mrun.py') == h:
                    return v
        try:
            st = json.load(open(os.path.join(self.F, 'state.json'), encoding='utf-8'))
            v = (st.get('memory') or {}).get('version')
            if v:
                return v
        except (OSError, ValueError):
            pass
        return '1.5'

    # ---------------------------------------------------------------- the plan
    def known_hashes(self, name):
        hs = {v[name] for v in PUBLISHED.values() if name in v}
        man = os.path.join(self.tools, MANIFEST)
        if os.path.exists(man):
            try:
                hs.add(json.load(open(man, encoding='utf-8'))['files'][name])
            except (KeyError, ValueError):
                pass
        return hs

    def plan_files(self):
        out = []
        for name in PROGRAMS + DOORS + GUIDE:
            src = source_of(name)
            dst = os.path.join(self.tools, name)
            new = sha(src)
            if not os.path.exists(dst):
                out.append({'file': name, 'action': 'install'})
            elif sha(dst) == new:
                out.append({'file': name, 'action': 'current'})
            elif sha(dst) in self.known_hashes(name):
                out.append({'file': name, 'action': 'replace'})
            else:
                out.append({'file': name, 'action': 'keep_changed',
                            'why': 'this copy differs from every published version: the owner or a session changed '
                                   f'it; the new version is put beside it as {name}.new-{self.target} to compare'})
        return out

    def lock(self, own_run=None):
        """A run that is writing holds the upgrade back, except the run of the session or task doing it."""
        for r in self.conn_ro.execute("SELECT t.id, r.started FROM run r JOIN thing t ON t.id=r.thing_id "
                                      "WHERE r.status='running'"):
            if own_run is not None and r['id'] == int(own_run):
                continue
            last = self.conn_ro.execute('SELECT max(at) FROM audit WHERE run_id=? OR thing_id=?',
                                        (r['id'], r['id'])).fetchone()[0] or r['started']
            age = (mdb.Door.as_time(mdb.local_now(self.tz)) - mdb.Door.as_time(last)).total_seconds() / 60
            if age < LOCK_MINUTES:
                return f'run {r["id"]} is writing (started {r["started"][:16]}); wait until it ends'
        return None

    def data_plan(self):
        """What the data steps would change, counted without changing anything."""
        c = self.conn_ro
        seed = mdb.load_seed()
        types = {r[0] for r in c.execute('SELECT code FROM type')}
        rules = {tuple(r) for r in c.execute('SELECT scope, action, actor, from_status FROM action_rule')}
        new_types = [t[0] for t in seed.TYPES if t[0] not in types]
        new_rules = {(r[0], r[1], r[2], r[3]) for r in seed.ACTION_RULES} - rules
        undated = self.undated(c)
        gone = {str(r[0]) for r in c.execute("SELECT new_value FROM audit WHERE action='retract_evidence'")}
        dups = 0
        for g in c.execute('SELECT group_concat(id) FROM evidence GROUP BY thing_id, source_id, quote '
                           'HAVING count(*)>1'):
            dups += max(0, len([i for i in g[0].split(',') if i not in gone]) - 1)
        return {'types_added': new_types, 'permission_lines_added': len(new_rules),
                'open_items_given_a_next_check': len(undated) if self.before('1.7') else 0,
                'duplicate_story_lines_retracted': dups if self.before('1.8') else 0}

    def before(self, release):
        return RELEASES.index(self.installed) < RELEASES.index(release) if self.installed in RELEASES else True

    @staticmethod
    def undated(c):
        out = []
        for r in c.execute("SELECT t.id, t.type, f.details FROM followup f JOIN thing t ON t.id=f.thing_id WHERE "
                           "t.type IN ('commitment','reply_needed','decision_needed','for_info') AND f.status IN "
                           "('open','deferred','new') AND f.due IS NULL AND f.next_check IS NULL"):
            d = json.loads(r['details'] or '{}')
            if not (r['type'] == 'decision_needed' and (d.get('old_question') or d.get('kind') == 'question')):
                out.append(r['id'])
        return out

    def check(self):
        files = self.plan_files()
        todo = [f for f in files if f['action'] != 'current']
        return {'installed': self.installed, 'this_release': self.target,
                'up_to_date': self.installed == self.target and not [f for f in todo if f['action'] != 'keep_changed'],
                'lock': self.lock(), 'files': files, 'data': self.data_plan(),
                'rules_to_propose': self.rule_notes(), 'after_upgrade': self.after_steps()}

    def after_steps(self):
        """1.9.1: steps outside the programs that the upgrade cannot do itself, named in its report until done. On
        4 December the programs moved to 1.9 and the panel page stayed on 1.8.3 for two days."""
        out = []
        try:
            st = json.load(open(os.path.join(self.F, 'state.json'), encoding='utf-8'))
        except (OSError, ValueError):
            st = {}
        url = (st.get('panel') or {}).get('url')
        if url:
            out.append(f'publish the panel page of release {self.target} (templates/panel/panel.html in the skill) to '
                       f'{url}, keeping its DEFAULT_LANG and db capability; until then the page warns that its release '
                       'differs from the programs')
        out.append(f'give the owner the skill of release {self.target} to save, so sessions follow the same release')
        return out

    def rule_notes(self):
        """Rule texts a release adds to the owner's manual (upgrades/<release>.md beside this program). The manual is
        the owner's: they are proposed, never written by this program; the skill shows them and adds what the owner
        approves."""
        out = []
        for v in RELEASES:
            if self.installed in RELEASES and RELEASES.index(v) <= RELEASES.index(self.installed):
                continue
            p = os.path.join(HERE, 'upgrades', f'{v}.md')
            if os.path.exists(p):
                out.append(p)
        return out

    # ---------------------------------------------------------------- apply
    def copies(self):
        """Upgrade copies, newest first, by the time each one recorded (never by folder name: 1.10 sorts before 1.9)."""
        out = []
        for d in glob.glob(os.path.join(self.F, 'archive', 'upgrade_*_to_*')):
            p = os.path.join(d, 'upgrade.json')
            if os.path.exists(p):
                info = json.load(open(p, encoding='utf-8'))
                out.append((info.get('started_at', ''), d, info))
        return [(d, info) for _, d, info in sorted(out, key=lambda x: x[0], reverse=True)]

    def unfinished(self):
        for d, info in self.copies():
            if info.get('state') == 'started' and not info.get('undone'):
                return d
        return None

    def apply(self, approval=None, own_run=None):
        why = self.lock(own_run)
        if why:
            raise mdb.Refused(why)
        half = self.unfinished()
        if half:
            raise mdb.Refused(f'an earlier upgrade stopped half way ({os.path.relpath(half, self.F)}); run --undo '
                              'first, which puts back the copy taken before it, then upgrade again')
        plan = self.check()
        changed_core = [f['file'] for f in plan['files'] if f['action'] == 'keep_changed' and f['file'] in CORE]
        if changed_core:
            raise mdb.Refused('these programs were changed in this installation: ' + ', '.join(changed_core) +
                              '. They work only together with the other programs of the same release, so nothing '
                              'was changed. The owner decides: keep this release, or replace them (their changes '
                              f'are then lost unless carried into the new version, beside each as <name>.new-{self.target} '
                              'after copying it there from the skill).')
        if plan['up_to_date'] and not plan['data']['types_added'] and not plan['data']['permission_lines_added']:
            return {'applied': False, 'why': f'already on {self.target}', **plan}
        base = os.path.join(self.F, 'archive', f'upgrade_{self.installed}_to_{self.target}_'
                                               f'{re.sub(r"[^0-9]", "", mdb.local_now(self.tz))}')
        where, n = base, 1
        while os.path.exists(where):
            n += 1
            where = f'{base}_{n}'
        os.makedirs(os.path.join(where, 'tools'))
        os.makedirs(os.path.join(where, 'db'))
        # 1. a full copy first: the database through SQLite's backup into a temporary file (a mounted folder may
        #    refuse SQLite's own writes there), then copied; the programs as they are
        try:
            src = mdb.connect(self.db)
            tmp = os.path.join(tempfile.mkdtemp(prefix='mupg_'), 'copy.db')
            dst = sqlite3.connect(tmp)
            src.backup(dst)
            dst.close()
            src.close()
        except sqlite3.OperationalError as e:
            raise mdb.Refused(f'the database could not be copied ({e}); nothing was changed, try again later')
        shutil.copyfile(tmp, os.path.join(where, 'db', 'marionette.db'))
        max_audit = sqlite3.connect(tmp).execute('SELECT coalesce(max(id),0) FROM audit').fetchone()[0]
        for name in PROGRAMS + DOORS + GUIDE + (MANIFEST,):
            p = os.path.join(self.tools, name)
            if os.path.exists(p):
                shutil.copyfile(p, os.path.join(where, 'tools', name))
        info = {'from': self.installed, 'to': self.target, 'started_at': mdb.local_now(self.tz), 'state': 'started',
                'max_audit_before': max_audit, 'approval': approval,
                'had': sorted(os.listdir(os.path.join(where, 'tools')))}
        self.write_info(where, info)   # from here on --undo can put everything back, even after a failure
        try:
            return self.apply_steps(plan, where, info, own_run)
        except sqlite3.OperationalError as e:
            info['error'] = str(e)
            self.write_info(where, info)
            raise mdb.Refused(f'the upgrade stopped half way ({e}); run --undo to put back the copy taken before it')

    def fixes_1_8(self, door, c, run):
        """1.8: duplicate story lines are marked retracted (never deleted); the guards that start now are dated, so
        they judge only what comes after the upgrade; the party that holds delegated items exists."""
        out = []
        n = 0
        gone = door.retracted_ids()
        for g in c.execute('SELECT thing_id, group_concat(id) ids FROM evidence GROUP BY thing_id, source_id, quote '
                           'HAVING count(*)>1').fetchall():
            keep = [i for i in sorted(int(x) for x in g['ids'].split(',')) if i not in gone]
            for eid in keep[1:]:
                door.do('retract_evidence', 'program', g['thing_id'], run=run, params={
                    'evidence_id': eid, 'reason': f'duplicate of story line {keep[0]} (same source and quote), 1.8'})
                n += 1
        if n:
            out.append(f'{n} duplicate story lines marked retracted (kept, hidden from views)')
        last = 0
        p = os.path.join(self.F, 'decisions.md')
        if os.path.exists(p):
            last = max([int(m) for m in re.findall(r'(?m)^- D(\d+) ', open(p, encoding='utf-8').read())] or [0])
        c.execute('BEGIN IMMEDIATE')
        c.execute("INSERT OR IGNORE INTO meta(key,value) VALUES('unclassified_guard_since',?)", (door.now()[:16],))
        c.execute("INSERT OR IGNORE INTO meta(key,value) VALUES('decision_file_rule_from',?)", (str(last + 1),))
        if not c.execute("SELECT value FROM meta WHERE key='marionette_party_id'").fetchone():
            door.ctx = {'actor': 'program', 'action': 'create', 'run': run, 'evidence_id': None, 'held': None}
            mar = door.new_thing('party', 'Marionette')
            c.execute("INSERT INTO party(thing_id,kind,relation,status) VALUES(?,?,?,'confirmed')", (mar, 'system', 'self'))
            c.execute("INSERT INTO meta(key,value) VALUES('marionette_party_id',?)", (str(mar),))
            out.append('the party "Marionette" that holds delegated items was created')
        c.execute('COMMIT')
        return out

    @staticmethod
    def write_info(where, info):
        with open(os.path.join(where, 'upgrade.json'), 'w', encoding='utf-8') as f:
            json.dump(info, f, ensure_ascii=False, indent=1)

    def apply_steps(self, plan, where, info, own_run):
        # 2. the programs
        done = []
        for f in plan['files']:
            name, act = f['file'], f['action']
            if act in ('install', 'replace'):
                shutil.copyfile(source_of(name), os.path.join(self.tools, name))
                done.append(f'{name}: {"installed" if act == "install" else "replaced"}')
            elif act == 'keep_changed':
                shutil.copyfile(source_of(name), os.path.join(self.tools, f'{name}.new-{self.target}'))
                done.append(f'{name}: kept (changed locally); new version beside it')
        # 3. the data, through the NEW door
        door = mdb.Door(self.db)
        c = door.conn
        seed = mdb.load_seed()
        c.execute('BEGIN IMMEDIATE')
        added_types = []
        for code, g, ar, en, st, fields in seed.TYPES:
            if not c.execute('SELECT 1 FROM type WHERE code=?', (code,)).fetchone():
                c.execute('INSERT INTO type(code,grp,name_ar,name_en,statuses,fields) VALUES(?,?,?,?,?,?)',
                          (code, g, ar, en, json.dumps(st), json.dumps(fields, ensure_ascii=False)))
                added_types.append(code)
        added_rules = 0
        for r in seed.ACTION_RULES:
            # "IS", not "=": a permission line for a new thing has no starting status (NULL), and NULLs never collide
            # in a UNIQUE index, so INSERT OR IGNORE alone would add those lines again on every upgrade
            if not c.execute('SELECT 1 FROM action_rule WHERE scope=? AND action=? AND actor=? AND from_status IS ?',
                             r[:4]).fetchone():
                c.execute('INSERT INTO action_rule(scope,action,actor,from_status,to_status,needs_evidence) '
                          'VALUES(?,?,?,?,?,?)', r)
                added_rules += 1
        c.execute('COMMIT')
        run = door.do('start', 'program', type='run', params={
            'title': f'upgrade {self.installed} to {self.target}', 'trigger_kind': 'upgrade'})['id']
        fixes = []
        if self.before('1.7'):
            nxt = (datetime.date.fromisoformat(door.now()[:10]) + datetime.timedelta(days=1)).isoformat()
            ids = self.undated(c)
            for tid in ids:
                door.do('set_next_check', 'program', tid, params={'next_check': nxt}, run=run)
            if ids:
                fixes.append(f'{len(ids)} open items had no due date and no next check; their next check is {nxt}')
        if self.before('1.8'):
            fixes += self.fixes_1_8(door, c, run)
        c.execute('BEGIN IMMEDIATE')
        c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('marionette_version',?)", (self.target,))
        c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('upgraded_at',?)", (door.now()[:16],))
        c.execute('COMMIT')
        door.do('close', 'program', run, params={'summary': {'upgrade': self.target, 'files': done, 'fixes': fixes}})
        max_after = c.execute('SELECT coalesce(max(id),0) FROM audit').fetchone()[0]
        door.conn.close()
        # 4. the manifest of what is installed now (only what this release installed: a copy the owner changed is
        #    never recorded as known, so a later upgrade keeps it too), state.json and runs.log
        kept = {f['file'] for f in plan['files'] if f['action'] == 'keep_changed'}
        files = {n: sha(source_of(n)) for n in PROGRAMS + DOORS + GUIDE if n not in kept}
        with open(os.path.join(self.tools, MANIFEST), 'w', encoding='utf-8') as f:
            json.dump({'version': self.target, 'files': files}, f, indent=1)
        info.update(state='done', max_audit_after=max_after, files=done, fixes=fixes)
        self.write_info(where, info)
        stp = os.path.join(self.F, 'state.json')
        if os.path.exists(stp):
            st = json.load(open(stp, encoding='utf-8'))
            st.setdefault('memory', {})['version'] = self.target
            with open(stp + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(st, f, ensure_ascii=False, indent=2)
            os.replace(stp + '.tmp', stp)
        with open(os.path.join(self.F, 'runs.log'), 'a', encoding='utf-8') as f:
            f.write(f'\n## {now_text(self.tz)} upgrade {self.installed} -> {self.target}\n'
                    f'Copy before: {os.path.relpath(where, self.F)}. Programs: {"; ".join(done) or "none"}. '
                    f'Types added: {", ".join(added_types) or "none"}. Permission lines added: {added_rules}. '
                    f'Data: {"; ".join(fixes) or "nothing to fix"}. Undo: upgrade.py --undo.\n')
        return {'applied': True, 'from': self.installed, 'to': self.target, 'copy': os.path.relpath(where, self.F),
                'files': done, 'types_added': added_types, 'permission_lines_added': added_rules, 'fixes': fixes,
                'rules_to_propose': plan['rules_to_propose'], 'after_upgrade': plan['after_upgrade']}

    # ---------------------------------------------------------------- undo
    def undo(self, own_run=None):
        why = self.lock(own_run)
        if why:
            raise mdb.Refused(why)
        live = [(d, i) for d, i in self.copies() if not i.get('undone')]
        if not live:
            raise mdb.Refused('there is no upgrade to undo')
        where, info = live[0]
        since = info.get('max_audit_after') or info['max_audit_before']
        after = sqlite3.connect(f'file:{self.db}?mode=ro', uri=True).execute(
            'SELECT count(*) FROM audit WHERE id>?', (since,)).fetchone()[0]
        aside = os.path.join(self.F, 'archive', f'undone_upgrade_{re.sub(r"[^0-9]", "", mdb.local_now(self.tz))}')
        n, base = 1, aside
        while os.path.exists(aside):
            n += 1
            aside = f'{base}_{n}'
        os.makedirs(os.path.join(aside, 'tools'))
        os.makedirs(os.path.join(aside, 'db'))
        shutil.copyfile(self.db, os.path.join(aside, 'db', 'marionette.db'))
        shutil.copyfile(os.path.join(where, 'db', 'marionette.db'), self.db)
        had = set(info.get('had') or os.listdir(os.path.join(where, 'tools')))
        for name in PROGRAMS + DOORS + GUIDE + (MANIFEST,):
            cur = os.path.join(self.tools, name)
            if os.path.exists(cur):
                shutil.copyfile(cur, os.path.join(aside, 'tools', name))
            if name in had:
                shutil.copyfile(os.path.join(where, 'tools', name), cur)
            elif os.path.exists(cur) and name == MANIFEST:
                os.replace(cur, os.path.join(aside, 'tools', name + '.moved'))
        info['undone'] = mdb.local_now(self.tz)
        self.write_info(where, info)
        stp = os.path.join(self.F, 'state.json')
        if os.path.exists(stp):
            st = json.load(open(stp, encoding='utf-8'))
            st.setdefault('memory', {})['version'] = info['from']
            with open(stp, 'w', encoding='utf-8') as f:
                json.dump(st, f, ensure_ascii=False, indent=2)
        with open(os.path.join(self.F, 'runs.log'), 'a', encoding='utf-8') as f:
            f.write(f'\n## {now_text(self.tz)} upgrade to {info["to"]} undone; back on {info["from"]}. The database '
                    f'as it was is kept in {os.path.relpath(aside, self.F)} ({after} changes recorded after the '
                    'upgrade are only there).\n')
        return {'undone': True, 'back_on': info['from'], 'changes_after_upgrade_kept_aside': after,
                'aside': os.path.relpath(aside, self.F)}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Bring a Marionette installation up to this release')
    ap.add_argument('--followup', required=True, help='the followup folder of the installation')
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--check', action='store_true')
    g.add_argument('--apply', action='store_true')
    g.add_argument('--undo', action='store_true')
    ap.add_argument('--approval', help="the owner's words agreeing, when a session applies it")
    ap.add_argument('--run', help='the run number of the session or task doing the upgrade, so its own lock does '
                                  'not hold it back')
    a = ap.parse_args(argv)
    try:
        u = Upgrade(a.followup)
        out = u.check() if a.check else u.apply(a.approval, a.run) if a.apply else u.undo(a.run)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    except mdb.Refused as e:
        print(json.dumps({'refused': str(e)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    sys.exit(main())
