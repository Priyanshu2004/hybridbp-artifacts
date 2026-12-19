# Bibliography audit — HybridBP manuscript

**Audit date:** 18 December 2026  
**Scope:** All 13 bibliography entries in `paper/hybridbp.tex`, including author/title, venue, year, page range, and DOI/identifier where available.

## Result

All 13 entries were checked against publisher, conference-program, proceedings, preprint, or established bibliographic records. Four entries were improved in the source: NovelBP journal metadata, McFarling's month, the TAGE paper page range, and the EngrXiv identifier/link. The IEEE DOI for dynamic history-length fitting was confirmed and retained.

| Ref. | Work | Audit result | Action |
|---|---|---|---|
| [1] | Bhargavi et al., NovelBP (2026) | IEEE record confirms title, authors, IEEE Embedded Systems Letters, vol. 18, no. 5, pp. 476–479, DOI 10.1109/LES.2026.3656681. | Added volume, issue, pages, month and DOI in standard journal form. |
| [2] | Yeh and Patt, two-level adaptive training (1991) | Title, authors, MICRO 24, pp. 51–61 and DOI 10.1145/123465.123475 verified. | No change. |
| [3] | Jiménez and Lin, perceptron prediction (2001) | HPCA 2001, pp. 197–206 and DOI 10.1109/HPCA.2001.903263 verified. | No change. |
| [4] | Jiménez, fast path-based neural prediction (2003) | MICRO-36 2003, pp. 243–252 and DOI 10.1109/MICRO.2003.1253199 verified. | No change. |
| [5] | McFarling, combining predictors (1993) | WRL Technical Note TN-36; cover identifies June 1993. | Added month. |
| [6] | Loh and Henry, fusion-based hybrid predictors (2002) | PACT 2002, pp. 165–176 and DOI 10.1109/PACT.2002.1106015 verified. | No change. |
| [7] | Seznec and Michaud, TAGE (2006) | Journal of Instruction-Level Parallelism, vol. 8, pp. 1–23 verified. | Added page range. |
| [8] | Seznec, O-GEHL analysis (2005) | ACM SIGARCH Computer Architecture News, vol. 33, no. 2, pp. 394–405 and DOI 10.1145/1080695.1070003 verified. | No change. |
| [9] | Juan, Sanjeevan and Navarro, dynamic history-length fitting (1998) | ISCA 1998 program and proceedings confirm title, authors, pp. 155–166; IEEE DOI 10.1109/ISCA.1998.694771 is confirmed. | Retained DOI. |
| [10] | Joshi, Ula and Anandh, Speculative GHR Forwarding (2026) | EngrXiv record confirms title, authors, 2026 posting, two versions and DOI 10.31224/7181. | Replaced direct PDF download URL with DOI landing URL. |
| [11] | Al-Otoom et al., AmpereOne performance verification (2026) | arXiv:2608.19300 record confirms title, author list and 2026 date. | No change; arXiv identifier is stable. |
| [12] | Ho et al., architecture validation (1995) | Title, author list, ISCA 1995 venue, and pages 404–413 are corroborated; secondary DOI records conflict. | Current manuscript omits the DOI pending direct ACM Digital Library confirmation. |
| [13] | Barboza et al., performance bug detection (2021) | HPCA 2021, pp. 545–556 and DOI 10.1109/HPCA51647.2021.00053 verified. | No change. |

## Citation coverage

A source scan of `paper/hybridbp.tex` finds in-text citations for all 13 `\\bibitem` keys. No uncited bibliography entry or unresolved citation key was found.

## Source links used for verification

1. IEEE Xplore NovelBP record: 
2. Yeh–Patt record: 
3. Jiménez–Lin record: 
4. Jiménez MICRO-36 record: 
5. McFarling WRL TN-36: 
6. Loh–Henry record: 
7. Seznec–Michaud paper: 
8. Seznec O-GEHL record: 
9. Juan et al. ISCA 1998 DOI: 
10. EngrXiv GHR preprint: 
11. AmpereOne preprint: 
12. Ho et al. architecture validation: 
13. Barboza et al. performance bug detection: 

## Limits of this audit

This is a bibliographic metadata and citation-coverage check, not a full literature-review audit. It does not establish that each citation is the best possible source for every sentence, nor does it verify the technical interpretation of every cited work. In particular, the NovelBP comparison and the discussion of stale/speculative GHR behavior still deserve final co-author review for technical framing.


## Follow-up locator review (2026-12-19)

- McFarling's WRL TN-36 now has a direct PDF locator in the manuscript.
- Seznec and Michaud's JILP TAGE paper has a direct publisher-hosted PDF locator; no DOI was identified in the bibliographic records consulted, so none was invented.
- The Ho et al. entry was changed to DOI `10.1145/223982.224450`. The same DOI appears in the reference list of arXiv:2608.19300 and in independent bibliographic records matching the exact title, authors, ISCA 1995 venue, and pages 404--413. The competing `10.1145/225830.224450` is not retained. The DOI `10.1145/223982.224450` is also listed for this exact work in the reference section of arXiv:2608.19300 and in independent bibliographic records. Direct ACM Digital Library landing-page access was unavailable during this pass; author-side click-through remains recommended.
- The 2026 NovelBP IEEE record, the EngrXiv GHR-forwarding DOI, and arXiv:2608.19300 remain traceable by their publisher/preprint records.


## v5.3 primary-source status clarification

The [1] IEEE Xplore record directly displays the title, authors, journal, volume 18, issue 5, pages 476–479, and DOI 10.1109/LES.2026.3656681. The [10] preprint is locatable through EngrXiv DOI 10.31224/7181; the EngrXiv listing confirms all three authors: Devansh Joshi, Shafin Ula, and Satya Anandh. The [11] arXiv record at  confirms the title, 19-author list, and 19 August 2026 submission date. For [12], an indexed bibliographic record matching Ho, Yang, Horowitz, Dill, the exact title, SIGARCH Computer Architecture News 23(2), pages 404–413 (1995), gives DOI 10.1145/225830.224450. The ACM Digital Library DOI landing page was not independently accessible in this verification pass; treat [12] as metadata-supported but pending a direct ACM DL confirmation before submission.


## v5.3.1 follow-up (2026-12-19)

- Ho et al. [12]: changed DOI to `10.1145/223982.224450`. The same DOI is cited in the reference list of the arXiv:2608.19300 paper and in multiple independent bibliographic records for the exact Ho et al. title, authors, ISCA 1995 pages 404--413. The competing `10.1145/225830.224450` is not retained. Direct ACM DL landing-page access was unavailable during this pass; final author-side click-through is still recommended.
- NovelBP [1]: IEEE Xplore record confirms title, authors, venue, volume/issue, pages, and DOI `10.1109/LES.2026.3656681`.
- AmpereOne [11]: arXiv record confirms title, 19 authors, and submission date 19 Aug 2026 for arXiv:2608.19300.
- Speculative GHR Forwarding [10]: DOI landing page could not be fetched directly in this pass. Keep the entry flagged for author-side confirmation of the complete author list and exact title before submission; do not infer the author list from secondary summary pages.


## v5.3.6 final reference disposition (2026-12-19)

This section supersedes conflicting provisional DOI notes above.

- **[1] NovelBP:** IEEE Xplore publisher record confirms the title, authors, *IEEE Embedded Systems Letters*, vol. 18, no. 5, pp. 476--479, and DOI `10.1109/LES.2026.3656681`.
- **[8] O-GEHL:** DOI formatting corrected to `10.1145/1080695.1070003`; the publisher DOI is indexed against André Seznec's paper in *ACM SIGARCH Computer Architecture News*, vol. 33, no. 2, pp. 394--405 (2005).
- **[10] Speculative GHR Forwarding:** EngrXiv/Engineering Archive record lists Devansh Joshi, Shafin Ula, and Satya Anandh, title, 2026 posting, and DOI `10.31224/7181`. The manuscript links to the DOI landing page.
- **[11] AmpereOne:** the primary arXiv record `arXiv:2608.19300` confirms title, authors, and submission date (19 August 2026).
- **[12] Ho et al.:** the ISCA 1995 proceedings entry (authors, title, pages 404--413) is corroborated by DBLP and Stanford author-profile records. The DOI remains **unresolved**: one secondary metadata page lists `10.1145/225830.224450`, while the AmpereOne arXiv bibliography and other records list `10.1145/223982.224450`. The ACM Digital Library record could not be directly confirmed in this pass. To avoid publishing a potentially incorrect identifier, the v5.3.6 manuscript cites the full proceedings entry without a DOI. The authors should add a DOI only after direct ACM confirmation.

All citation keys remain cited in the body. The above primary/secondary-source distinctions are deliberate; do not describe [12]'s DOI as publisher-verified.
