# Test bed: the real app against a real copy of the database

Built Dec 3, 2026. Before this, checks ran the screens against a recording, which shows what the app sends but never
runs the database's own rules. Here the app's own files run in Chrome, every call goes to a local Postgres that holds
live's functions, triggers and data, and each step is checked in the database afterwards.

Nothing here connects to Supabase while a test runs, and nothing can touch live.

## What is in this folder

| File | What it is |
|---|---|
| `pull.sql` | The three read-only queries that copy live's schema `hq` (tables, constraints, indexes, views, functions, triggers) and its rows. Run each with the Supabase connector's `execute_sql` on live (`hkllbpipcfzzppbgkzrh`). Each result is too large to show and is saved to a file by the session. |
| `parse.py` | Turns a saved connector result into JSON. |
| `build.py` | Builds the local database `spood_base` from those three JSON files: `ddl_raw.json`, `data_rest.json`, `data_orders.json`. Same sort order as live (ICU `en-US`), time zone UTC. |
| `dbserve.py` | Serves the app's files and answers `/__rpc/<function>` from the local database the way Supabase's API does (named arguments, sets as arrays, a raised exception as HTTP 400 with `message`, `code`). |
| `stubdb.js` | Stands in for supabase-js in the page. It only forwards calls; no rules live in it. `window.__delay` (ms), `window.__offline`, `window.__fail[fn]` make a slow connection, no connection, or a refusal. |
| `rigdb.py` | Starts the server and Chrome, makes a fresh copy `spood_run` of `spood_base` for each run, real mouse presses (`press`), database reads (`q`, `q1`). |
| `flows.py` | The steps people take: enter an order, tick packed, line menu, order status, Print Plan assign/start/finish/finalize, Inventory count, plus `screen_vs_db`. |
| `a1.py` … `j1.py` | The suites (see the list below). |
| `run.sh`, `all.sh` | Run one suite with a time limit, or all of them. Output goes to `out_<suite>.txt`; `all.sh` writes `summary.txt`. |

## Set up in a session (about ten minutes)

1. Start Postgres 16 as the `postgres` user on port 54329 (a session has it at `/usr/lib/postgresql/16/bin`):
   `initdb -D pg -A trust -U postgres`, then `pg_ctl -D pg -o '-p 54329 -c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp -c fsync=off' start`.
2. `pip install "psycopg[binary]" playwright --break-system-packages`. Chrome is at `/usr/bin/google-chrome`.
3. Run the three queries in `pull.sql` on live. Parse each saved result: `python3 parse.py <saved file> ddl_raw.json`, then `data_rest.json`, then `data_orders.json`.
4. `python3 build.py`. Seven "rematch_lines" lines are expected: constraint triggers are listed twice in the catalog and are created with the other triggers.
5. Prove the copy: `md5` of every function's text, and of `hq.read_orders('open')`, `hq.catalog_options()`, `hq.read_collections()` and the print plan must equal live's (the queries are at the bottom of `pull.sql`).
6. `./all.sh`, or `./run.sh a1.py`. `APP_PATH=/next/ ./run.sh c1.py` runs a suite at the preview address.

The pulled data holds customer names. **Keep `ddl_raw.json`, `data_*.json` and every `out_*.txt` out of this repo.**
The suites use made-up customers that start with "ZZ".

The copy of live changes every day, and the made-up orders share its shelf with the real ones. A check must not lean on what live happened to hold when it was written: free pieces for a test item with `free_up` in `flows.py` before the first page opens, and count pieces in bins from what is already there (Dec 12: `a2`, `k1`, `m1` and `h1` failed for that reason alone).

The off-site backup file would be a better source than the three queries, but a session cannot download a workflow artifact (the storage host is blocked).

## To try a database change

Apply the migration file to `spood_base` with `psql -f`, run the suites, then apply it to the test copy and to live and compare `md5(pg_get_functiondef(...))` with the local copy.

## The suites

| Suite | What it does with real presses, and checks in the database |
|---|---|
| `a1` | Enter an order; tick and untick a shelf piece; every line-menu state; states after a refresh and a full reload |
| `a2` | Pack, Mark Done, Undo, Done locked while a line is unpacked, Duplicate, Delete (packed shelf piece goes back) |
| `c1` | Print Plan: add a piece to a printer's plate, start, finish, finalize; the line follows; pack from a print |
| `s1` | Print Plan dock (Dec 12): no printer picked; pick a printer and add; the button stays put and a double tap is one tap; a tap on the tick takes the piece off; three adds with no wait; the plate's counts (plus, typed, minus, cross); the item search (orders first, then stock on the Inventory row); Undo; Printing; two people at once with a stale save replayed; History; add to a printing batch; finish and finalize |
| `d1` | Form saves on an order that has marks (header, add, quantity, remove); Kelly saving a form or a status from an out-of-date screen |
| `d2` | Same box ticked by two people; two ticks at the same moment; six ticks on a slow connection; double tap; no connection; a refusal |
| `e1` | Stock print raises the shelf, Undo; a Done and packed line against Start, Finish, Finalize from someone else's out-of-date plan |
| `f1` | Inventory count; who gets the shelf piece by ship date; a packed piece stays packed; scrap; scrap too many; count typed while someone packs |
| `g1` | Line of two; Printing… from Bin View; reset then print; send back from the queue; Needs printing holds while a stock piece prints |
| `h1` | Real data: open and save every open order in the form; nothing else may change |
| `h2` | Real data: tick every box that can be ticked, check each, untick all; lines and shelf end where they started |
| `h3` | Real data: finish and finalize every batch that is printing; lines, shelf, Undo |
| `h4` | Real data: ten real pieces on five printers, printed, finalized, packed, finished orders marked Done; both people's screens against the database |
| `i1` | The order flow on a phone-sized screen; Take from another order (printed piece) |
| `j1` | Take from another order while the piece is printing, and while it waits for review |
| `k1` | A piece printed for an order shows as stock in its bin and stays with that order until packed; Done by hand counts the same; a stock print never marks an order line Done |
| `m1` | Small Magnetic: a background insert on a magnetic order is saved in that size and a hide stays Small; latch-size shelf pieces are not offered to it; the two sizes are counted apart; the wrong piece is flagged, never changed, and fixed by picking the size |
| `p1` | Door in the variation name: a piece for a magnetic enclosure reads "Magnetic, Small" and its twin "Latch, Small" on Bin View, Inventory and the Print Plan; typed words still find the right piece; the stored size and every count are unchanged; giving or taking away a door size renames the item's other sizes. `SHOTS=<path prefix>` saves three screenshots |
| `q1` | Pieces follow the enclosure: opening an order sizes a saved floor, wrap or background for the order's enclosure and says so; a packed line, a Done line and a size picked by hand in the form are left alone and flagged; a latch-size piece that was queued comes off the queue, one that was printing stays on the printer as a stock print and goes to the latch shelf count; the real flagged orders. Needs `migrations/20261205_item_change_releases_print.sql` on the local copy |
| `r1` | An item change keeps the marks: a color changed on a Done line (from a form opened before the Done), a packed line (shelf pieces follow the item, back and forth), a Needs printing line and a finalized print all keep their mark and are flagged "Was …"; the flag goes when someone sets the line again or the item is changed back; a line with no mark is just changed; a print still on a printer is let go (Dec 5); a shipped order corrected afterwards moves no stock. Needs `migrations/20261212_item_change_keeps_marks.sql` on the local copy |
| `t1` | Purchased-item groups (Dec 16): a card whose lines carry item numbers keeps each item's pieces together, enclosure line first, with a thin divider between items and before hand-typed lines; a card with none reads as before; a tick lands on the right line; a form save keeps the numbers; Rows, Compact and a phone-width screen. `SHOTS=<path prefix>` saves two screenshots. Needs `migrations/20261216_line_item_no.sql` on the local copy |
| `n1` | Done is stock: Done adds to an item's stock number, packing takes it out, and a Done piece that leaves a bin any other way (set back, line removed, order deleted) goes to the shelf; a slip, a Take and a plan Undo move nothing. Needs `migrations/20261204_done_is_stock.sql` on the local copy |

## What it does not cover

- Sign-in, and the permissions of the `authenticated` role: calls run as the database owner with a signed-in user's claims set.
- The published page itself and a real phone's touch screen.
- `/test/`: it calls functions that only the test copy has. Build the local copy from the test copy (`ibjgaqpzlkcjcuhyedhg`) to run it.
- Items and Collections editors, Customers, the Etsy and Shopify readers.
