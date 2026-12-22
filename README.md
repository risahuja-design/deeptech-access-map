# Deep tech access map: India

**Which Indian deep tech companies can sell, to whom, and what stands in the way?**

A working product is not a market. In India, four gates stand between the two:

| Gate | The question |
|---|---|
| Permission | Is it licensed to make, launch, fly or export this? |
| Proof | Has it passed the test or certification its buyer needs? |
| Buyer | Is there an order, or a route to one? |
| Ownership | Do the rules accept who owns the company? |

This repository has two parts: a [map of 22 companies](MAP.md) against those gates, and a calculator that shows which markets a funding round would close.

## The calculator

A company is 40% foreign-owned. It sells 20% to a foreign fund:

```
> python map.py round --foreign 40 --sold 20 --new-foreign 100

Foreign ownership: 40.0% -> 52.0%

CLOSED    Defence: the preferred route for Indian designs ...   <-- CHANGES
APPROVAL  Space: rockets and their systems ...                  <-- CHANGES
CLOSED    Chips: Semicon 2.0 design support ...                 <-- CHANGES
OPEN      Defence: selling parts to an eligible prime contractor ...
```

The last line matters as much as the others. A parts supplier appears to keep access that a company bidding directly would lose.

Each rule in [`data/rules.json`](data/rules.json) says where it comes from, who it binds, and how sure I am.

## What the first version showed

- **Ownership was unknown for all 19 private companies.** I found no public source that settled it for any of them. For the three listed companies, I found only partial shareholding data. It should be an early question to a founder, not a late one for a lawyer.
- **Proof is the most common known obstacle:** pending for 14 of 22.
- **Only 7 of 22** had a buyer I could confirm from a page I opened.

"Unknown" means not found in public. It does not mean a company has failed.

## Run it

Python 3.10 or newer. Nothing to install.

```
python map.py check                    test every entry against the evidence rules
python map.py build                    rebuild MAP.md and docs/index.html
python map.py own 55                   markets open at 55% foreign ownership
python map.py diff old.json            what changed since an earlier version
python -m unittest discover tests
```

`check` refuses to mark a gate "cleared" without a source link, or if nobody opened the page.

## How it is made

I set the direction and approved the approach. AI agents helped design the gates and evidence rules, did the research and wrote the code under my direction. They follow [`CLAUDE.md`](CLAUDE.md). First version: 22 December 2026.

## Limits

- Public sources only, mostly press reports and company statements.
- Several rules were read through a law firm or adviser's summary. `rules.json` says which.
- A company below an ownership limit can still fail on who controls it.
- This is a first check. It is not legal or investment advice.

Found a mistake? Open an issue with a source, and I will correct it.

MIT licence.
