# Buried Ask Finder

![Buried Ask Finder dashboard running on the synthetic sample](docs/dashboard.jpg)

Count how many words someone has to read before your email asks for anything.

Most of us explain first and ask last. The reader gets the background, the history and the caveats, and the thing you need from them sits in the last line. Buried Ask Finder reads a draft or a folder of sent mail, finds the first request in each email, and counts the words in front of it. Then it hands you the same email with the ask moved to the top.

**Who it is for:** anyone who sends email and waits for answers. It runs on your own machine.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/buried-ask-finder && pip install -e .
buried-ask sample --html dashboard.html
```

No dependencies beyond Python 3.10+.

## Use it on your own email

```bash
buried-ask draft.txt                     # one draft: verdict plus an ask-first version
pbpaste | buried-ask -                   # whatever is on the clipboard (macOS)
buried-ask Sent.mbox --html sent.html    # a batch of sent mail
```

It reads `.txt`, `.md`, `.eml` and `.mbox` files, or a folder of them. Google Takeout exports Gmail as `.mbox`; pick only the Sent label. If the export mixes sent and received mail, add `--from you@example.com`. Quoted replies and signature blocks after `-- ` are removed before counting.

One draft looks like this:

```text
The ask starts after 61 words, about 15 s of reading: BURIED.
  > So could you send the deposit?
No reply-by date. The reader cannot tell if it is due today or next month.

Ask-first draft (words moved, none added):

  | Hi Ana,

  | Could you send the deposit?

  | The hall called back. They have one Saturday left in March and it goes to whoever pays
  | first. ...
```

## The dashboard

`--html PATH` writes one self-contained HTML page with no internet requests. Open it in any browser. Each column is one email, read from the top down. A line sweeps down word by word and each ask lights up when the line reaches it: orange if it is buried, white if it came early. Below that are the deepest asks and the one number that matters. Press **Replay** to watch again. The chart shows the latest 24 emails; the totals cover all of them.

The page contains subject lines and ask sentences from your mail, so treat `sent.html` like the mail itself.

## Sample output (synthetic data)

```text
Buried Ask Finder  24 emails read

Words before the ask, typical email: 92  (about 23 s of reading)
Ask starts after word 40: 18 of 22 (82%)
No reply-by date: 14 of 22
More than one ask: 1    Hedged ask: 3    No ask found: 2

Deepest asks:
  words  email                              the ask
    166  Street parking on our block        Please sign the petition at my front door before December 12.
    148  Refund for order 58120             Please email me a return label and confirm the refund amount.
    138  Kitchen quote                      Can you split the quote into labor, cabinets and tile?
    136  Deposit for unit 4B                Please send the deposit to my new address, which is below...
    109  Noise after ten                    Would you mind turning the bass down after ten?
    107  Website for the club               It would be great if you could change the schedule and the...
    103  Question about the workshop        Is there still a spot open for the January session?
    101  Reference letter                   Would you be willing to write one of them?

No ask found: Photos from the hike, Minutes from the board meeting

Ask-first draft of "Street parking on our block" (words moved, none added):

  | Dear neighbors,

  | Please sign the petition at my front door before December 12.

  | As many of you know, the street has been tight since the townhouses were finished. I
  | counted cars on three weeknights last month and found between 41 and 46 cars for 38
  | spaces. On trash day it is worse, because the truck cannot make the turn at the corner
  | and has skipped us twice. I called the city to see what our options are. The person I
  | spoke with was helpful. A permit zone needs signatures from 60 percent of households, a
  | short form, and one hearing, and the whole process takes around four months. The cost is
  | $25 a year for each car, and guests would get a book of day passes. Some of you have
  | told me you like the idea, and some of you would rather leave things alone, which I
  | understand. Nothing is decided yet and the hearing is open to everyone. The city only
  | needs one contact person for the block, and I am willing to do that part.

  | Your neighbor at 118,
  | Sam
```

## How it works (offline mode, the default)

1. **Split the email into sentences**, counting every word from the greeting on.
2. **Find the first ask.** Rules look for direct requests ("could you", "please send", "are you able to"), hedged ones ("I was wondering if you could") and questions aimed at the reader. Courtesy lines such as "let me know if you have any questions" and "please find attached" are skipped.
3. **Measure the depth.** Words before the ask, and seconds of reading at 238 words a minute, the average adult silent reading rate in [Brysbaert's 2019 review](https://www.bps.org.uk/research-digest/most-comprehensive-review-date-finds-average-persons-reading-speed-slower).
4. **Call it buried past word 40**, about 10 seconds of reading. That line is a choice made for this tool, not a research finding. Change it with `--limit`.
5. **Check for a reply-by date** in the ask or the sentence after it.
6. **Move the ask up.** The ask-first draft moves your own words and adds none.

"Typical" means the median.

## AI mode (optional)

```bash
export ANTHROPIC_API_KEY=...   # your own key, never committed
buried-ask Sent.mbox --ai
```

Claude rewrites the three deepest-buried emails with the ask first, keeps the facts the reader needs, marks where a date is missing, and says what it cut. **This sends the text of those three emails to the Claude API.** Nothing is sent without `--ai`. The model is one constant, `MODEL` in `buriedask/ai.py`. If the call fails, the offline report still prints.

## Limits

- English only, and the rules miss some asks. "The form is still blank" is a request to anyone who knows you, but not to this tool. It will also flag an occasional question that asks for nothing.
- The rules were written alongside the sample, so the clean result on the sample is not an accuracy score.
- The ask-first draft moves a sentence as it stands. If the ask says "one of them", you may need to say what "them" is.
- Some emails should not open with the ask: bad news, condolences, a first hello. The tool counts words and does not judge tone.
- It measures where the ask sits. It does not predict whether you will get a reply.

## Tests

```bash
pip install -e '.[test]' && pytest -q
```

`scripts/make_sample.py` regenerates the sample. Every person, place and email in it is invented.

Built with Claude by Matt Alberts
