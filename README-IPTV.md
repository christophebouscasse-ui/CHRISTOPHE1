# 📺 Listes IPTV gratuites "perso" (Fire Stick)

Générées depuis [iptv-org](https://github.com/iptv-org/iptv) (flux publics gratuits, re-testés toutes les 24 h).
**Mise à jour automatique tous les 15 jours** via GitHub Actions (voir § Auto-update).

## Fichiers (branche `vibe/iptv-monde-perso-17299a`)

| Fichier | Contenu | Chaînes (01/12/2026) |
|---|---|---|
| `iptv-francophone.m3u` | 🗣️ **Toutes les chaînes francophones** du monde (iptv-org `languages/fra` : FR, BE, CH, CA, LU, MC, Afrique francophone…) | 488 |
| `iptv-perso-ca-be-ch-cn-fr.m3u` | 🇨🇦 CA + 🇧🇪 BE + 🇨🇭 CH + 🇨🇳 CN + 🇫🇷 FR (version légère) | 809 |
| `iptv-monde-perso.m3u` | 🌍 Monde entier | 11 589 |
| `iptv-theme-news.m3u` | 📰 News du monde | 1 074 |
| `iptv-theme-sport.m3u` | ⚽ Sport du monde | 532 |
| `iptv-theme-films.m3u` | 🎬 Films / cinéma du monde | 785 |
| `iptv-theme-series.m3u` | 📺 Séries du monde | 478 |

## URLs directes (à copier dans le lecteur IPTV)

Base : `https://raw.githubusercontent.com/christophebouscasse-ui/CHRISTOPHE1/vibe/iptv-monde-perso-17299a/`

```
…/iptv-francophone.m3u               (TOUTES les chaînes francophones)
…/iptv-perso-ca-be-ch-cn-fr.m3u     (léger : CA+BE+CH+CN+FR)
…/iptv-monde-perso.m3u              (monde entier)
…/iptv-theme-news.m3u               (news monde)
…/iptv-theme-sport.m3u              (sport monde)
…/iptv-theme-films.m3u              (films monde)
…/iptv-theme-series.m3u             (séries monde)
```

## Utilisation sur Fire Stick

- **VLC** (Appstore Amazon) : Média → Ouvrir un flux réseau → coller l'URL.
- **TiviMate / OTT Navigator / IPTV Smarters** : ajouter une playlist M3U → coller l'URL.
  Plusieurs playlists possibles (Smarters/OTT gratuits ; TiviMate premium ≈ 5 $/an) → charger plusieurs fichiers ci-dessus.

## Auto-update tous les 15 jours 🤖

- Workflow : `.github/workflows/iptv-update.yml` + script `scripts/update_iptv_playlists.py`.
- **Cron `0 6 */15 * *`** (jours 1 et 16, 06:00 UTC) : les cron GitHub ne tournent que sur la branche par défaut (`main`) → **merger la PR** ouverte depuis `vibe/iptv-monde-perso-17299a` pour activer la mise à jour auto.
- **Manuel** : Actions → « IPTV playlists - mise a jour auto » → Run workflow (choisir la branche `vibe/iptv-monde-perso-17299a`). Le workflow régénère les 6 fichiers depuis iptv-org et pousse sur la branche (les URLs raw restent identiques).
- Régénération manuelle locale : `python scripts/update_iptv_playlists.py`.

## Notes

- `[Geo-blocked]` dans un nom de chaîne → **VPN sur le pays concerné** (NordVPN : Toronto 🇨🇦, Bruxelles 🇧🇪, Zurich 🇨🇭). `[Not 24/7]` = flux intermittent.
- ~70 % des flux répondent à un instant donné (liste communautaire re-testée toutes les 24 h) : zapper si un flux ne démarre pas.
- 100 % gratuit et légal (flux rendus publics par les ayants droit) — ne pas utiliser pour des chaînes payantes.
