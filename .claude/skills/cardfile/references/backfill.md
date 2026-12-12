# Backfilling a cardfile

A backfilled card is rebuilt later from a written record rather than written when the step was taken. Backfill
when the work is still live, or when someone asks how a result or a default came about. Don't do it for its own
sake: about ten cards from half a dozen records takes half an hour of reading.

## What counts as a record

These are the sources, most direct first:
1. **Commits.** What changed and when; the message often says why.
2. **Notes and study summaries.** What was asked and found, and how it is known.
3. **Issue or ticket comments.** Decisions, rulings, and the owner's answers.
4. **Committed figures and tables.**
5. **The owner's words.** Use them quoted, with their date, from wherever they were written down.

Memory is not a record. Sessions don't share it, and a conversation is compacted or ends. A session may use what
the owner said earlier in its own conversation, but should first write it into a record (an issue comment, a
note), quoted and dated, and cite that record.

## How

1. **List the records in time order.** Use the commit log, the notes folder, the issue's comments, and the
   study's header (its script and commit).
2. **Write one card per recorded step or decision.** That means one note, one commit with its reason, or one
   ruling. Steps nobody wrote down are lost. Don't invent them: they are what live cards are for.
3. **Fill only what the record supports.** Leave the other fields empty. Write `none recorded` where the absence
   is itself the finding, such as `baby step: none recorded` on a step that built a benchmark without a real
   case. Put the record in `source:`.
4. **Link the cards with `after`** where one record cites or answers another. Where the order is your own
   reading, say so in the card's text.
5. **Figures:** take a committed one, or make it again with the study's script at its recorded commit where the
   data are available. Otherwise the card has none. The checker lists it, and whoever holds the data can add it.
6. **Run the checker and report what fails.** Backfilled cards are checked like any other. Where history fails a
   check, the failure is the finding. Don't adjust cards to make it pass.

## Worked example

Someone asks how a method for one kind of scan came to be the default. Six records exist:
- the bench's notes and its rule table;
- a design study's page;
- the analyst's study of real scans;
- the owner's comments on the issue;
- a note answering the owner's question.

The cardfile rebuilt from them holds eleven cards:
- **The bench's two cards** are synthetic, have no real card before them, and adopted a rule. The checker fails
  both ("synthetic before any real case", "adopted with no real card on its path"). That is exactly where the
  work went wrong.
- **The analyst's real-data cards** pass. They have no figures yet, because the pages were never committed; the
  checker lists them, and the analyst adds the figures from the data.
- **A fork** (a synthetic study proposed to settle the background) carries the owner's quoted answer, "no", and
  is drawn as dropped.
- **The last card** is the open fix, where live cards take over from the backfilled ones.
