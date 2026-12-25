import json
import unittest
import numpy as np
import pandas as pd
from analytics import DATA, ROOT, ALL, ROLE, LABELS, percentiles, seasons


class TestDati(unittest.TestCase):
    def test_percentili(self):
        p = pd.DataFrame(0.,index=range(6),columns=LABELS.keys())
        p['role'] = ['Punte']*4+['Portieri','N.d.']
        p['minutes'] = [500,500,450,44,600,700]
        p['xg'] = [1,1,3,2,4,0]
        pct,n = percentiles(p,450,ROLE)
        np.testing.assert_allclose(pct.xg[:4],[200/3,200/3,100,200/3])
        self.assertTrue(pct.vaep.isna().all())
        self.assertTrue(pct.xg[4:].isna().all())
        self.assertEqual(list(n),[3,3,3,3,1,0])
        pct,n = percentiles(p,450,ALL)
        self.assertEqual(pct.xg[5],20)
        self.assertEqual(n[5],5)

    def test_storico(self):
        self.assertGreaterEqual(len(seasons()),14)
        for season in seasons():
            with self.subTest(season=season):
                path = DATA/season
                t,l,a = [pd.read_parquet(path/(k+'.parquet')) for k in ('squadre','giocatori','azioni')]
                self.assertEqual(len(t),2*json.loads((path/'info.json').read_text())['partite'])
                self.assertTrue(t.groupby('match_id').size().eq(2).all())
                self.assertFalse(l.duplicated(['match_id','team_id','player_id']).any())
                self.assertTrue(l.minutes_played.gt(0).all())
                self.assertEqual(set(l.match_id),set(t.match_id))
                home,away = [g.set_index('match_id').sort_index() for g in (t[t.home],t[~t.home])]
                for k,v in [('xg','xga'),('psxg','psxga'),('gf','ga'),('vaep','opp_vaep')]:
                    np.testing.assert_allclose(home[k],away[v])
                    np.testing.assert_allclose(away[k],home[v])
                self.assertAlmostEqual(a.xg.sum(),t.xg.sum())
                self.assertAlmostEqual(t.vaep.sum(),t.off.sum()+t['def'].sum())
                self.assertTrue((t.xt_failed_loss>=0).all())

    def test_milan(self):
        t = pd.read_parquet(DATA/'2026-2027/squadre.parquet')
        g = t[(t.team=='AC Milan')&(t.date<='2026-12-21')]
        self.assertEqual((len(g),g.gf.sum(),g.ga.sum()),(16,32,16))
        np.testing.assert_allclose(g[['xg','xga','vaep']].sum(),[28.441624,21.215176,31.605116],atol=1e-6)

