# 📺 Listes IPTV gratuites "perso" (Fire Stick)

Générées le 2026-11-29 depuis [iptv-org](https://github.com/iptv-org/iptv) (flux publics gratuits, re-testés toutes les 24 h).

## Fichiers

| Fichier | Contenu | Taille |
|---|---|---|
| `iptv-perso-ca-be-ch-cn-fr.m3u` | 🇨🇦 CA + 🇧🇪 BE + 🇨🇭 CH + 🇨🇳 CN + 🇫🇷 FR → **809 chaînes uniques** (version légère, chargement rapide) | ~190 Ko |
| `iptv-monde-perso.m3u` | 🌍 **Monde entier → 11 589 chaînes uniques** | ~2,6 Mo |

## URLs directes (à copier dans le lecteur IPTV)

```
https://raw.githubusercontent.com/christophebouscasse-ui/CHRISTOPHE1/vibe/iptv-monde-perso-17299a/iptv-perso-ca-be-ch-cn-fr.m3u
https://raw.githubusercontent.com/christophebouscasse-ui/CHRISTOPHE1/vibe/iptv-monde-perso-17299a/iptv-monde-perso.m3u
```

## Utilisation sur Fire Stick

- **VLC** (Appstore Amazon) : Média → Ouvrir un flux réseau → coller l'URL.
- **TiviMate / OTT Navigator / IPTV Smarters** : ajouter une playlist M3U → coller l'URL (TiviMate gratuit = 1 playlist ; premium ≈ 5 $/an = illimité → charger les 2 fichiers).

## Notes

- Les noms contenant `[Geo-blocked]` nécessitent un **VPN sur le pays concerné** (ex. NordVPN : serveur Toronto 🇨🇦, Bruxelles 🇧🇪, Zurich 🇨🇭). `[Not 24/7]` = flux intermittent.
- ~70 % des flux répondent à un instant donné (liste communautaire re-testée toutes les 24 h par iptv-org) : zapper sur une autre chaîne si un flux ne démarre pas.
- Contenu 100 % gratuit et légal (flux rendus publics par les ayants droit) — ne pas utiliser pour des chaînes payantes.
- Régénération : fusionner les playlists `https://iptv-org.github.io/iptv/index.m3u` (monde) ou `countries/{ca,be,ch,cn,fr}.m3u` (léger), dédoublonner par URL, garder une seule ligne `#EXTM3U`.
