# <Dataset in words>

This form describes one kind of data and the work around it, so that it can be brought into the data warehouse without losing what it means. Two people fill it in together: the **domain expert**, who works with the data, and the **engineer**, who will build it.

- Answer in your own words. No knowledge of databases is needed.
- Describe what really happens, exceptions included, not what should happen.
- If nobody knows the answer yet, write it under [Open questions](#12-open-questions) rather than guessing.
- One form is for one kind of data. If each row can describe two different things, that is two forms.

| | |
|---|---|
| Domain expert | |
| Engineer | |
| Who to ask when the domain expert is away | |
| Last changed | |

## 1. The work today

- **What is this data about, and why is it collected?**
- **How is it collected, step by step?** Who does it, where, with what instrument or program, and when.
- **Where is it written down now?** Paper, a spreadsheet, a program, an instrument's own memory.
- **What happens to it afterwards?** Who uses it, and for which decisions.
- **What goes wrong, or takes too long, today?**
- **What should stay exactly as it is?**

## 2. Examples

Bring real ones: they answer many of the questions below.

- **A good example**, complete and correct:
- **Bad examples**, if there are any, and what is wrong with each:

## 3. How the data will arrive

- **How will it come in?** A file somebody makes, a file a program exports, or typed into a web app made for it.
- **If it is a file**: which program makes it, and can its layout be changed?
- **How often**, and is there a time it must be in by?
- **How much at once?** About how many rows, and the fewest and the most that are normal.
- **Can a submission be late, incomplete or missing?** What does that mean when it happens?
- **Is there older data to bring in too?** From when, and is it in the same layout?

## 4. What one row is

- **One row describes one:**
- **What tells two rows apart?** The fewest columns that together point at exactly one real thing or event:
- **The same one is sent again**: does the new one replace the old one, or is it a mistake?
- **Something was wrong and is corrected later**: who corrects it, and how?
- **Something must be deleted**: can that happen, and when?

## 5. The columns

One line per column, in the order of the example.

| Column, as it is spelled | What it means | Unit | Kind (text, number, date, date and time, yes or no, one of a list) | Can it be empty? When? | Lowest and highest, or the list of values | Decimals that matter | Example |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

- **Columns nobody uses:**
- **Columns that are calculated from others**, and how:
- **Columns that name something listed elsewhere** (a place, an instrument, a product), who keeps that list, and how often it changes:

## 6. Dates and times

- **How are they written?** Copy one exactly as it appears:
- **Whose clock is it?** The person's, the instrument's or the program's, and in which time zone:
- **What moment is it?** When it happened, or when it was written down:
- **Which day does a row belong to**, if the work passes midnight or is written down a day later?

## 7. When a value is missing

| What is written | What it means (not measured, not applicable, forgotten, zero) | In which columns it is allowed |
|---|---|---|
| nothing, left empty | | |
| `n.a` | | |
| | | |

## 8. What is right and what is wrong

A submission that breaks a rule is refused as a whole, and corrected by whoever sent it. So a rule is something that must **never** happen, not something unusual.

Think of: a value too low or too high, a value that must be filled in, dates in the wrong order, two columns that only make sense together, two rows that cannot both be true, too few or too many rows.

| # | The rule | A wrong example | What the person who must correct it should read |
|---|---|---|---|
| 1 | | | |

- **Who corrects a refused submission?**
- **Unusual but possible**: values that look wrong and are not, and must be accepted:
- **Different spellings that mean the same** and may be corrected without asking anyone:

  | Written | Means |
  |---|---|
  | | |

## 9. The web app

*Only if the data will be typed into a web app.*

- **Who uses it, where, and on what?** A phone, a tablet or a computer, standing or sitting, with gloves, without internet.
- **In what order is the work done?** The screen should follow it.
- **What is sent together, in one go?**
- **What can the app fill in by itself?** Such as the time, or the list of rows expected.
- **A row can be skipped on purpose**: when, and must the person say why?
- **A row is still open when the person wants to send**: may they send anyway, and what does the open row then mean?
- **It is sent a second time**: when is that normal, and what does it replace?

## 10. What should come out

- **Who will read it, and in what?** Excel, Power BI, an app.

  | Who | In what | What they want to see or decide |
  |---|---|---|
  | | | |

- **How soon after it is sent must it be there?**
- **How is it summed up?** Per day, per place, an average, a total, the latest one:
- **How many decimals should be shown?**
- **Must rows skipped or left empty be visible?**
- **Which other data should it be seen next to**, and what do the two have in common?
- **Is there a report today that it replaces, or that must give the same numbers?**
- **Who must not see it?** Names of people, or anything confidential:

## 11. Words

The words used at work, so the warehouse uses the same.

| Word | What it means | Words that are confused with it |
|---|---|---|
| | | |

- **What should this data be called?**

## 12. Open questions

| Question | Who will find out | Answer |
|---|---|---|
| | | |

## 13. Agreed

The domain expert has read the answers back and they describe the work correctly.

| Name | Date |
|---|---|
| | |
