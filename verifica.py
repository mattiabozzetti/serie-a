"""Verifica offline degli originali PannaData Serie A."""
import hashlib
import json
from pathlib import Path


import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent / "recupero"
SOURCE = ROOT / "parquet"
OUT = ROOT / "verifica"
OUT.mkdir(exist_ok=True)
SERIE_A = [("competition", "=", "Serie_A")]


def check_files(root, source, out):
    release = json.loads((root / "release.json").read_text())
    assets = {x["name"]: x for x in release["assets"]}
    manifest = []
    for path in sorted(source.glob("*.parquet")):
        asset = assets[path.name]
        with path.open("rb") as f:
            digest = "sha256:" + hashlib.file_digest(f, "sha256").hexdigest()
        if digest != asset["digest"] or path.stat().st_size != asset["size"]:
            raise ValueError(f"File discordante dalla release: {path.name}")
        manifest.append(dict(file=path.name, updated_at=asset["updated_at"], sha256=digest[7:],
                             rows=pq.ParquetFile(path).metadata.num_rows, url=asset["browser_download_url"]))
    pd.DataFrame(manifest).to_csv(out / "fonti.csv", index=False)


def audit_sources():
    check_files(ROOT, SOURCE, OUT)


def coverage(source=SOURCE, out=OUT):
    fixtures = pd.read_parquet(source / "opta_fixtures.parquet", filters=SERIE_A)
    lineups = pd.read_parquet(source / "opta_lineups.parquet", filters=SERIE_A)
    players = pd.read_parquet(source / "opta_players.parquet")
    f = fixtures.query("match_status == 'Played'").set_index("match_id", verify_integrity=True).sort_values("match_date")
    events = source / "events_Serie_A.parquet"
    count = pd.read_parquet(events, columns=["match_id"]).match_id.value_counts()

    f["eventi"] = count.reindex(f.index, fill_value=0)

    goals = pd.read_parquet(events, columns=["match_id","team_id","qualifier_json"],
                            filters=[("type_id","=",16), ("period_id","in",[1,2])])
    own = goals.qualifier_json.str.contains(r'"28"\s*:', na=False)
    for side, other in [("home","away"), ("away","home")]:
        scored = goals.team_id.eq(goals.match_id.map(f[side+"_team_id"]))
        conceded = goals.team_id.eq(goals.match_id.map(f[other+"_team_id"]))
        totals = goals.loc[(scored & ~own) | (conceded & own),"match_id"].value_counts()
        f[side+"_ricostruiti"] = totals.reindex(f.index, fill_value=0)
    f["score_ok"] = (f.home_ricostruiti == pd.to_numeric(f.home_score)) & (f.away_ricostruiti == pd.to_numeric(f.away_score))
    f["titolari"] = lineups.groupby("match_id").is_starter.sum()
    f["minuti_mancanti"] = lineups.minutes_played.isna().groupby(lineups.match_id).sum()
    f["idonea"] = f.eventi.ge(1000) & f.score_ok & f.titolari.eq(22) & f.minuti_mancanti.eq(0)
    keys = ["season","match_date","home_team","away_team","home_score","away_score","eventi",
            "home_ricostruiti","away_ricostruiti","score_ok","titolari","minuti_mancanti","idonea"]
    f[keys].to_csv(out / "partite.csv")
    f.loc[~f.idonea,keys].to_csv(out / "eccezioni.csv")
    summary = f.groupby("season").agg(giocate=("season","size"),eventi=("eventi","sum"),
              punteggi_coincidenti=("score_ok","sum"),idonee=("idonea","sum"),ultima=("match_date","max"))
    summary.to_csv(out / "stagioni.csv")
    print(summary,summary.sum(numeric_only=True),sep="\n")
    print("Gare eventi fuori calendario giocato",len(count.index.difference(f.index)))
    latest = f[f.season.eq(f.season.max())]
    teams = pd.concat([latest.assign(team=latest[s+"_team"]) for s in ["home","away"]])
    overview = teams.groupby("team").agg(gare=("season","size"),eventi=("eventi","sum"),
               idonee=("idonea","sum"),ultima=("match_date","max"))
    overview.to_csv(out / "squadre.csv")
    print(overview)
    print("Doppioni formazione",lineups.duplicated(["match_id","team_id","player_id"]).sum())
    for name, df in [("calendario",fixtures),("formazioni",lineups),
                     ("giocatori",players[players.player_id.isin(lineups.player_id)])]:
        df.to_parquet(out / f"{name}_serie_a.parquet",index=False)
    return f


if __name__ == "__main__":
    audit_sources()
    coverage()
