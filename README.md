# Hangul Patch Studio installer source and checksums

Hangul Patch Studio publishes free unofficial Korean localization patches for games that players already have installed.

This repository documents public Windows installers by game and patch release. Each release page links to the official download, lists SHA-256 for the ZIP and each installer EXE, and identifies the installer source files verified against that executable.

## For Steam Support

- [Probably Stolen 20261120](installers/probably-stolen/20261120/) includes the installer UI, install and uninstall engine, and checksums for the public ZIP and the installer EXE.
- [Underkeep 20261119](installers/underkeep/20261119/) includes the same evidence for the standard Windows release.

The reference releases also include their Windows build recipes and PyInstaller configurations. [Probably Stolen build](installers/probably-stolen/20261120/build/) · [Underkeep build](installers/underkeep/20261119/build/)

## Verify a download

1. Open the game and release directory below and use the official download link.
2. On Windows run `Get-FileHash -Algorithm SHA256 -LiteralPath 'path-to-file'` in PowerShell against the complete ZIP.
3. Extract the ZIP and run the same command against the named EXE. Compare each result with the corresponding line in `SHA256SUMS.txt`. The two files have different hashes.

The Windows source files in these snapshots were checked by compiling the source with the relevant Python version and comparing the resulting bytecode, constants, and module structure with the code embedded by PyInstaller. The comparison ignores source paths and line metadata during static inspection. Any unmatched module is identified on its release page. Steam Deck scripts, where listed, are byte-for-byte copies from the public ZIP.

The source snapshots cover our installer logic. The game, patch payload, and bundled dependencies are distributed separately through the release links.

## Windows releases

| Patch | Release | Installer source |
| --- | --- | --- |
| 디필레이드 (Defilade) | [20270102_02](installers/defilade/20270102_02/) | Verified |
| 디필레이드 (Defilade) | [20270102](installers/defilade/20270102/) | Verified |
| Probably Stolen | [20261231](installers/probably-stolen/20261231/) | Verified |
| 몽땅 캔으로(Can 'Em All) | [20261230](installers/can-em-all/20261230/) | Verified |
| 디필레이드 (Defilade) | [20261230](installers/defilade/20261230/) | Verified |
| 와일더미스 (Wildermyth) | [20261229](installers/wildermyth/20261229/) | Verified |
| 타이니 로그 (Tiny Rogues) · Steam alpha | [20261228](installers/tiny-rogues/20261228/) | Verified |
| 폴아웃 4 (Fallout 4) | [20261226](installers/fallout-4/20261226/) | Verified |
| 디필레이드 (Defilade) | [20261226](installers/defilade/20261226/) | Verified |
| 타이니 로그 (Tiny Rogues) · Steam alpha | [20261225](installers/tiny-rogues/20261225/) | Verified |
| Prehistoric Kingdom (프리히스토릭 킹덤) | [20261225](installers/prehistoric-kingdom/20261225/) | Verified |
| Prehistoric Kingdom (프리히스토릭 킹덤) | [20261223](installers/prehistoric-kingdom/20261223/) | Verified |
| Prehistoric Kingdom (프리히스토릭 킹덤) | [20261218](installers/prehistoric-kingdom/20261218/) | Verified |
| Probably Stolen | [20261224_02](installers/probably-stolen/20261224_02/) | Verified |
| Probably Stolen | [20261224](installers/probably-stolen/20261224/) | Verified |
| 더 길드1 리메이크: 유로파 1410 (The Guild 1 Remake: Europa 1410) | [20261224](installers/the-guild-europa-1410/20261224/) | Verified |
| 레카 (REKA) | [20261223](installers/reka/20261223/) | Verified |
| 캐쥬얼티스 언노운 (Casualties: Unknown) | [20261223](installers/casualties-unknown/20261223/) | Verified |
| 타이니 로그 (Tiny Rogues) · Steam alpha | [20261223](installers/tiny-rogues/20261223/) | Verified |
| 언더킵 (Underkeep) | [20261218_02](installers/underkeep/20261218_02/) | Verified |
| 언더킵 (Underkeep) | [20261218](installers/underkeep/20261218/) | Verified |
| Am I Nima | [20261212](installers/am-i-nima/20261212/) | Verified |
| Probably Stolen | [20261212_02](installers/probably-stolen/20261212_02/) | Verified |
| 언더킵 (Underkeep) | [20261212_02](installers/underkeep/20261212_02/) | Verified |
| 언더킵 (Underkeep) | [20261212](installers/underkeep/20261212/) | Verified |
| Probably Stolen | [20261212](installers/probably-stolen/20261212/) | Verified |
| 스타샌드 아일랜드 (Starsand Island) | [20261230](installers/starsand-island/20261230/) | Verified |
| 스타샌드 아일랜드 (Starsand Island) | [20261217](installers/starsand-island/20261217/) | Verified |
| 스타샌드 아일랜드 (Starsand Island) | [20261211](installers/starsand-island/20261211/) | Verified |
| Probably Stolen | [20261210](installers/probably-stolen/20261210/) | Verified |
| Welcome to Elderfield | [20261208](installers/welcome-to-elderfield/20261208/) | Verified |
| Little Rocket Lab (리틀 로켓 랩) | [20261206](installers/little-rocket-lab/20261206/) | Verified |
| 스타샌드 아일랜드 (Starsand Island) | [20261204](installers/starsand-island/20261204/) | Verified |
| 더 길드1 리메이크: 유로파 1410 (The Guild 1 Remake: Europa 1410) | [20261204](installers/the-guild-europa-1410/20261204/) | Verified |
| 커스 오브 레스트헤이븐 (Curse of Resthaven) | [20261201](installers/curse-of-resthaven/20261201/) | Verified |
| Am I Nima | [20261130](installers/am-i-nima/20261130/) | Verified |
| 블러드 웨스트 (Blood West) | [20261129](installers/blood-west/20261129/) | Verified |
| 커스 오브 레스트헤이븐 (Curse of Resthaven) | [20261127](installers/curse-of-resthaven/20261127/) | Verified |
| 어메이징 위저드 (An Amazing Wizard) | [20261126](installers/an-amazing-wizard/20261126/) | Verified |
| 와일더다크 (Wilderdark) | [20261126](installers/wilderdark/20261126/) | Verified |
| 타이탄폴 2 (Titanfall 2) | [20261125](installers/titanfall-2/20261125/) | Verified |
| 언더킵 (Underkeep) | [20261125](installers/underkeep/20261125/) | Verified |
| 테일즈 프롬 더 보더랜드 (Tales from the Borderlands) | [20261125](installers/tales-from-the-borderlands/20261125/) | Verified |
| 드레스메이커 (Dressmaker) | [20261124](installers/dressmaker/20261124/) | Verified |
| Welcome to Elderfield | [20261122](installers/welcome-to-elderfield/20261122/) | Verified |
| Probably Stolen | [20261120](installers/probably-stolen/20261120/) | Verified |
| 이스케이프 아카데미 2: 백 투 스쿨 (Escape Academy 2: Back 2 School) | [20261120](installers/escape-academy-2/20261120/) | Verified |
| 더 길드1 리메이크: 유로파 1410 (The Guild 1 Remake: Europa 1410) | [20261120](installers/the-guild-europa-1410/20261120/) | Verified |
| 언더킵 (Underkeep) | [20261119](installers/underkeep/20261119/) | Verified |
| 스타샌드 아일랜드 (Starsand Island) | [20261112](installers/starsand-island/20261112/) | Verified |
| 퀸즈 도메인 (Queen's Domain) | [20261112](installers/queens-domain/20261112/) | Verified |
| 몽땅 캔으로(Can 'Em All) | [20261112](installers/can-em-all/20261112/) | Verified |
| 언더테일 (UNDERTALE) | [20261111](installers/undertale/20261111/) | Verified |
| 실버 파인즈 (Silver Pines) | [20261107](installers/silver-pines/20261107/) | Verified |
| DIVE or DIE | [20261106](installers/dive-or-die/20261106/) | Verified |
| 아웃라스트 (Outlast) | [20261103](installers/outlast/20261103/) | Verified |
| FAITH: The Unholy Trinity | [20261103](installers/faith-the-unholy-trinity/20261103/) | Verified |
| 더 드리프터 (The Drifter) | [20261030](installers/the-drifter/20261030/) | Verified |
| 캐시 레인 디렉터즈 컷 (Kathy Rain: Director's Cut) | [20261027_03](installers/kathy-rain-directors-cut/20261027_03/) | Verified |
| 캐시 레인 (Kathy Rain) | [20261026_02](installers/kathy-rain/20261026_02/) | Verified |
| 캐시 레인 2: 예언자 (Kathy Rain 2: Soothsayer) | [20261026_02](installers/kathy-rain-2/20261026_02/) | Verified |
| 페일 비욘드 (The Pale Beyond) | [20261022_02](installers/the-pale-beyond/20261022_02/) | Verified |
| 와일더미스 (Wildermyth) | [20261020_02](installers/wildermyth/20261020_02/) | Verified |
| ASKA (아스카) | [20261020](installers/aska/20261020/) | Verified |
| 타이니 로그 (Tiny Rogues) | [20261002](installers/tiny-rogues/20261002/) | Verified |
| 스캐브랜드 (Scavland) | [20260930](installers/scavland/20260930/) | Verified |
| Sailing Era (세일링 에라) | [20260916](installers/sailing-era/20260916/) | Verified |
| Little Rocket Lab (리틀 로켓 랩) | [20260915](installers/little-rocket-lab/20260915/) | Verified |
| Look Outside (룩 아웃사이드) | [20260915](installers/look-outside/20260915/) | Verified |
| Super Night Riders S1 | [20260910](installers/super-night-riders-s1/20260910/) | Verified |
| Prehistoric Kingdom (프리히스토릭 킹덤) | [20260904](installers/prehistoric-kingdom/20260904/) | Verified |
