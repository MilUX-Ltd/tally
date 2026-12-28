# Money data

`money.json` shows where UK defence contract money goes: by UK region, to which Tally companies, and to suppliers overseas. It is built by `scripts/build_money.py` from public award notices. It holds no company revenue figures.

Contains public sector information licensed under the Open Government Licence v3.0.

## Sources

- **Contracts Finder** (OCDS search API), award notices.
- **Find a Tender** (OCDS release packages API), award notices. Since 24 February 2025 notices above the procurement thresholds are published here rather than on Contracts Finder. `money.json` lists it under `sources` only when its notices were read; see the coverage note below.
- **postcodes.io**, to place a supplier's postcode in a region.

All three are free and need no key. Contracts Finder and Find a Tender are published under the Open Government Licence v3.0, and the attribution above must stay with the data wherever it is shown.

## Period

Awards dated from 1 January 2023 to the build date, by award date. Years are calendar years. The period actually covered by the current file is stated in its `period` field and in the coverage note below.

## Rules

1. **Defence buyers only.** A notice counts when its buyer name matches an explicit allowlist: Ministry of Defence (MOD), Defence Equipment and Support, Defence Infrastructure Organisation, Submarine Delivery Agency, Dstl, Defence Digital, the Defence and Security Accelerator and UK Defence Innovation, UK Hydrographic Office, Royal Navy, British Army, Royal Air Force, Atomic Weapons Establishment, Defence Nuclear Organisation, Defence Electronics and Components Agency, and the Single Source Regulations Office. The list is at the top of the script.
2. **Value.** Award values in pounds only, rounded to whole pounds. Awards in other currencies are counted in `excluded.non_gbp` and left out of totals. An award shared by several suppliers is split equally between them.
3. **Frameworks.** Framework agreements and dynamic purchasing systems carry a ceiling, not spend. Their award notices are counted in `excluded.frameworks` and left out of totals. Call-offs from a framework or a dynamic purchasing system are real orders and are counted. A notice is read as a framework from its procurement details or title, or from a description that says a framework itself was set up, such as "has awarded a 5 year Framework Agreement".
4. **Place.** A UK supplier is placed in one of the 12 Tally regions by its postcode (postcodes.io, with terminated postcodes and outcodes as fallbacks). Without a usable postcode, the build uses the NUTS region code Find a Tender gives, then the town, but only when every city or town of that name is in the same region. A supplier whose address names another country, in the country field or at the end of the address, is shown under `overseas` by country; Jersey, Guernsey, the Isle of Man and Gibraltar are not UK regions. A supplier that cannot be placed counts under `unplaced`.
5. **Duplicates.** Since 24 February 2025 an above-threshold award can appear on both services. The same supplier within three days of the same award date on both counts once, with the Find a Tender value. Buyers often give the two notices award dates further apart than that, so the same supplier also counts once when the values agree within 0.5%, the dates are within 120 days, and the titles share a contract number or two telling words.
6. **Notices the buyer mistyped or published twice.** Contracts Finder only. An awarded value exactly 100 times the notice's own contract value is the pence typed as pounds, so the contract value is counted. An award of £1m or more that is at least 100 times a contract value of £1,000 or more is held back: it is not counted until a person has checked it (see "Awards held back" below). Any other award of 10 or more times the contract value is counted as published and listed in the build log. When a buyer corrects a notice by publishing a new one, the feed carries both and marks neither: the same buyer, supplier, award date, title and awarded value on different notices counts once, from the notice published last. Two real orders that match on all five would also count once.
7. **Tally companies.** A supplier is matched to a Tally company by Companies House number where the notice gives one, otherwise by normalised name (lower case, punctuation and suffixes such as Ltd, Limited, PLC, LLP, UK, Group and Holdings removed). A name shared by two Tally companies is not used. A missed match is preferred to a wrong one.
8. **No personal data.** A supplier is named only when it is clearly a registered organisation: it has a Companies House number, its name ends in a legal form such as Ltd, PLC, LLP, GmbH or AB, or it is a university or public body. Other suppliers count in the totals but are never named.
9. **Supplier size.** Each supplier's size, small or medium-sized (SME) or large, is the size it declared on the notice (`details.scale`). Where a notice gives none, the size the same supplier declared on another notice in the data is used, matched by Companies House number when the notice gives one, otherwise by normalised name (but not a name used by more than one Companies House number), unless it declared both sizes. Where an award appears on both services, the size on the dropped duplicate is kept when the kept notice gives none. Otherwise the size is not known.

## Fields

- `regions.<year>.<region>`: total value and number of awards, the part won by Tally companies (`tally_value`, `tally_count`), and up to five top suppliers. `sme_value`, `sme_count`, `large_value` and `large_count` give the money and awards to suppliers of each size; the rest of `value` and `count` is size not known.
- `overseas.<year>.<country>`: the same for suppliers outside the UK.
- `unplaced.<year>`: value and count that could not be placed.
- `companies.<Tally company>`: each award with date, value, buyer, title and the public notice link. The title is the notice's title; where a notice gives none, the start of its description (up to 200 characters), and failing that the notice reference.
- `excluded`: the number of framework or DPS awards and non-sterling awards left out.

## Known gaps

- **Award values are whole-contract values, not annual spend.** A five-year contract counts in full in the year it was awarded, so one large award can dominate a year or a region.
- **Frameworks are excluded.** Their ceilings are not spend. Spend through a framework appears only when a call-off is published as its own notice, and many are not.
- **Government-to-government purchases do not appear**, such as equipment bought from the United States through Foreign Military Sales.
- **Only notices published on Contracts Finder and Find a Tender are counted.** Contracts exempt from publication for security reasons, and spend that is never published as an award notice, are not here.
- **Place is the supplier's notice address**, usually a registered office, not where the work is done. Groups with a London or South East head office pull value there.
- **Some notices published under a defence buyer are subcontracts** let by a prime contractor (for example infrastructure supply chain notices). They are counted as published.
- **Supplier size is self-declared** when a supplier registers on Contracts Finder or Find a Tender, and is not checked. A UK company owned by a larger group may declare itself an SME. Find a Tender omits the size for about four in ten suppliers.
- **Coverage.** Both services limit how fast they can be read. The period and sources actually covered by the current file are recorded below.

## Coverage of the current file

Built on 20 November 2026. Preview build, not yet the full period.

- **Period covered: awards dated 16 April 2026 to 20 November 2026.** Both services rate-limit by address (HTTP 429 with a two-minute wait after a few dozen requests, about four to six requests a minute sustained), so the full period from 1 January 2023 would have taken many hours of fetching. The fetch ran most recent first and stopped after about 90 minutes; the build starts the period where both services are complete in the cache.
- Contracts Finder: 328 pages of award notices (about 21,000 notices, all buyers, some read twice where a window was split), one window per weekday and one per weekend, each window halved when it reached the service's limit of five pages per query.
- Find a Tender: 97 pages (7,912 notices, all buyers), weekly windows from 13 April 2026. Find a Tender gives the value and signature date on the contract rather than the award, and the build reads them from there.
- Requests: about 550 in all, including retries after rate limiting, plus a handful of postcodes.io lookups.
- Awards dated before 16 April 2026 but published inside the window are left out, so a year is never partly counted.
- Supplier size (UK regions): SME £195.9m over 64 supplier shares, large £3,148.5m over 148, not known £18.8m over 2. Where an award appears on both services, the size from the dropped duplicate is kept; two more sizes are filled from the same supplier's other notices.
- A rerun with the same cache folder extends the period backwards without fetching again what it already holds.

## Values Find a Tender multiplies

The older defence notices (under Directive 2009/81/EC) let a buyer enter a yearly or monthly value and a number of years or months. The feed publishes the two multiplied together. MOD buyers mostly enter the contract's total in that box, so the published value is several times too high: £188.5m became £12.4bn for one 66-month contract.

The build divides the value back to what the buyer entered. It keeps the multiplied value only when the same award on Contracts Finder is within 25% of it. The build log lists every one.

This was checked on 27 December 2026 against defence notices from 27 weeks of 2025 and 2026. Of the multiplied values with the same contract on Contracts Finder, 14 were totals and 1 was a yearly value. A true yearly or monthly value with no matching Contracts Finder notice is therefore counted too low.

## Rebuilding

```
python3 scripts/build_money.py all --cache <folder outside the repository>
```

Raw downloads stay in the cache folder and are never committed. A rerun reads pages already in the cache and does not fetch them again.

## Awards held back

An award far above its notice's own contract value means one of the two is wrong, and the notice rarely says which. Such an award is left out of `money.json` altogether, so it is in no total and on no company page, until someone checks it. The refresh run's summary page lists each one with its link.

To release one, open the notice, decide the right value and add an entry to `award-checks.json`:

- `notice`: the id at the end of the notice link. `awarded`: the awarded value exactly as published.
- `count`: the value Tally should use. It can differ from `awarded` when the evidence shows what was meant. `null` leaves the award out, for a notice that repeats another.
- `why`: the evidence.

An entry works for any award on either service, not only one held back, so the same list corrects a smaller slip or a duplicate once someone has found the evidence. For a Find a Tender notice, `notice` is its number, such as `010149-2023`. An award on both services needs an entry for each.

If the buyer later changes the awarded value, the entry stops matching and the notice is treated like any other again. A contract value under £1,000 is ignored, because buyers type £1 or similar as a placeholder on real contracts. Awards are held back automatically on Contracts Finder only; Find a Tender notices do not carry the two values in the same way.

## Suppliers that go by another name

`supplier-names.json` lists legal names, with company numbers, that belong to a company Tally lists under a different name. Awards to them are credited to that Tally company, so a subsidiary's award counts for its parent.

- A name goes in only after a person has checked it at Companies House. `why` records what they found.
- The company number decides first. A name is used only when the notice gives no number, or the same one.
- `checked` is the date the list was last checked. Check an entry again when a company is sold: the award should follow the company that now holds it.
