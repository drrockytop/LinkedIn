"""Regenerate buriedask/data/sent_sample.mbox. Every person, place and email here is invented."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "buriedask" / "data" / "sent_sample.mbox"
ME = "Sam Rivera <sam@example.com>"

EMAILS = [
("Garden club plant sale", """Hi Priya,

It was good to see everyone on Saturday, and the new raised beds look great. I have been going back over the plant sale from last spring, because I keep thinking about how the line backed up once the tomatoes went out. We had one cash box and one card reader, and the card reader dropped its connection twice before ten o'clock. A few people gave up and left, which was a shame after all that work on the seedlings.

I think two tables would fix most of it, one for vegetables and one for everything else. Could you run the second table from 9 to 11?

Thanks,
Sam"""),
("Invoice 2214", """Hi Marcus,

Could you resend invoice 2214 with the correct address by Thursday? The one I have shows our old unit number, so the office will not accept it.

Thanks,
Sam"""),
("Kitchen quote", """Hi Dale,

Thanks again for coming out on Tuesday and for taking the time to look under the sink as well. We have talked it over a few times since then. The layout you sketched with the longer counter is the one we both like, and moving the fridge to the other wall makes more sense than I expected. We did get one other quote, which came in lower, but it left out the tile and the disposal of the old cabinets, so it is hard to compare the two side by side. The other thing on our minds is timing, because we have guests staying the second week of February and would rather not be cooking on a camp stove while they are here. I also measured the window again and it is 34 inches, not 36. Can you split the quote into labor, cabinets and tile?

Best,
Sam"""),
("Saturday carpool", """Hi all,

Saturday's game moved to the north field, and kickoff is now 8:30 instead of 10. The north field is the one behind the library, where parking fills up fast, and last time three cars ended up on the grass and got a note from the groundskeeper. I can take four kids in my car if everybody is at my house by 7:45. That still leaves three kids and the big bag of balls. Who can drive the other three?

Sam"""),
("Book club in January", """Hi everyone,

What a good night. I am still thinking about the ending, and I have changed my mind about the brother at least twice since Thursday. Thank you to Lena for hosting and for the soup.

For January we had three titles on the list. One of them is over 600 pages, which might be a lot over the holidays. One is only out in hardcover, and the library has nine holds on it. The third is short and easy to find used. I was wondering if you could each reply with your first choice by Sunday.

Happy reading,
Sam"""),
("Deposit for unit 4B", """Hello Ms. Okafor,

I hope your week is going well. I moved out of 4B on October 31 and left both sets of keys with the front desk, along with the garage remote. Before I left I patched the nail holes in the bedroom, had the carpet cleaned, and took photos of every room with the date showing. The walkthrough with Jerome took about twenty minutes and he said everything looked fine. He did mention the blinds in the living room, but those were already bent when I moved in and they are on the checklist I signed at the time. I have attached that checklist and the photos. It has now been 33 days and I have not received the deposit or a letter about it. My lease says it is returned within 30 days. Please send the deposit to my new address, which is below, by December 10.

Regards,
Sam Rivera"""),
("Photos from the hike", """Hi Tom,

The photos came out better than I thought they would, given the fog. I put all of them in the shared album. The one of you on the ridge with the dog is my favorite of the whole day. My knees have forgiven me, mostly. What a great way to spend a Sunday.

Sam"""),
("Question about the workshop", """Hi Renee,

I saw the flyer for the beginner woodworking workshop at the community center and it caught my eye right away. I have wanted to learn to make a proper joint for years. So far I have built one bookshelf, which leans, and a planter box that did better. I own a drill, a circular saw and a decent set of clamps, and I have most Tuesday evenings open through the winter. The flyer said the class covers hand tools in the first half and the table saw in the second half. It did not list the price or the class size. Is there still a spot open for the January session?

Thanks,
Sam"""),
("Talk for the maker meetup", """Hi Jo,

Would you give a 15 minute talk at the February maker meetup? People still bring up your clock repair story, and the theme that night is fixing old things. We meet on February 9 at 6:30 and there is a projector.

Sam"""),
("Street parking on our block", """Dear neighbors,

As many of you know, the street has been tight since the townhouses were finished. I counted cars on three weeknights last month and found between 41 and 46 cars for 38 spaces. On trash day it is worse, because the truck cannot make the turn at the corner and has skipped us twice. I called the city to see what our options are. The person I spoke with was helpful. A permit zone needs signatures from 60 percent of households, a short form, and one hearing, and the whole process takes around four months. The cost is $25 a year for each car, and guests would get a book of day passes. Some of you have told me you like the idea, and some of you would rather leave things alone, which I understand. Nothing is decided yet and the hearing is open to everyone. The city only needs one contact person for the block, and I am willing to do that part. Please sign the petition at my front door before December 12.

Your neighbor at 118,
Sam"""),
("Reference letter", """Hi Dr. Lindqvist,

I hope the semester is wrapping up smoothly and that the new lab space is finally open. I still use the notebook habits from your methods course every week, and I told a colleague about your three question rule only last month. I have some news on my side. I am applying to a part time certificate program in data analysis that starts in the spring. It meets two evenings a week and finishes with a project. The application is short, but it needs two letters, and one has to come from someone who has graded my work. Would you be willing to write one of them? The deadline is January 8.

With thanks,
Sam"""),
("Gutter repair", """Hi Luis,

The gutter over the back door came loose again in the storm on Monday night. You reattached that same section in May, and it held through the summer without any trouble. I went up the ladder this morning and it looks like two of the brackets pulled out of the wood, and the board behind them feels soft when I press on it. Water is now running down next to the door frame. I put a bucket under it for now. More rain is forecast for the weekend. Are you able to come by before Saturday?

Thanks,
Sam"""),
("Holiday potluck list", """Hi team,

Please reply with the dish you are bringing by Wednesday. So far we have two salads and no dessert. The room is ours from noon to two.

Sam"""),
("Refund for order 58120", """Hello,

I ordered a pair of hiking boots from your site on November 3, in size 10. The box arrived on November 9 and the order number on the slip was right, but the boots inside were a size 8. I used the chat on your site the same evening and was told a label would arrive by email within two days. It did not come. I wrote again on November 14 and received an automatic reply with a case number, which is 77-3021. I called on November 18, waited 25 minutes, and was told the case had been closed because I had not sent the boots back, which I could not do without the label. The boots are still in the box and have not been worn. I would like a refund and not an exchange, since I have bought a pair somewhere else in the meantime. Please email me a return label and confirm the refund amount.

Sam Rivera"""),
("Choir rehearsal time", """Hi Anneke,

Last night sounded so much better than the week before, especially the middle section. The altos have really found it. I have been thinking about the schedule for the last two weeks before the concert. The church needs the hall back at eight on Tuesdays now, so we lose half an hour each time. A few people also have a long drive in the dark and would like to get home earlier. Starting at six would give us the full two hours again. Do you think six o'clock works for the tenors?

Sam"""),
("Trip dates", """Hey Nico,

I finally sat down with the calendar for the canyon trip. Flights on the Thursday are about $90 cheaper than on the Friday, and the campground opens its spring reservations on December 15 at eight in the morning. The sites by the river were gone in eleven minutes last year, so we do need to be quick. I also found the old packing list and we brought far too much food last time. The weather in late April looks about right, cool at night and dry. I am fine with either week. Which one works for you, April 16 or April 23?

Sam"""),
("Minutes from the board meeting", """Hi all,

The minutes from Monday are attached. The short version is that the roof reserve is on track, the painting contract went to the second bidder, and the bike room gets a new lock this month. The next meeting is January 11 at seven in the lobby. Thanks to Gwen for taking notes.

Sam"""),
("Volunteer shifts at the food pantry", """Hi everyone,

Thank you for an incredible November. We packed 412 boxes in four Saturdays, which is the most this group has done in a month, and the new shelving made a real difference. December will be busier. Donations usually double in the two weeks before the holidays, and the delivery truck now comes on Fridays as well, so we need people to unload before the Saturday shift can start. The Friday shift runs from four to six and involves some lifting. The Saturday shift stays the same, nine to noon, mostly sorting and packing. Parking is easier on Fridays. Can you sign up for at least one Friday in December? The sheet is linked below. Please also tell me if you have a hand truck we could borrow. And let me know your T-shirt size, since we are ordering on the 9th.

Gratefully,
Sam"""),
("Piano lessons", """Hi Mr. Abara,

My neighbor gave me your name and could not say enough good things. I played until I was about twelve and then stopped, and I have always regretted it a little. There is an old upright in our hallway that was tuned last spring, so I have no excuse left. I can still read music, slowly. I am hoping to learn a few pieces well and have no plans to perform. Evenings after six are best for me, and I could also do a Saturday morning. Do you have room for an adult beginner?

Best,
Sam"""),
("Draft budget for the reunion", """Hi Carla,

I put the reunion budget in the shared sheet. The hall is the biggest line at $900, then food at about $14 a person. I used 60 people, which is what we had last time. The band is not in there because I do not have a price yet. Can you check the food number before I send it to everyone?

Sam"""),
("Noise after ten", """Hi Ben,

I hope the new place is starting to feel like home. It is a nice building once you learn which elevator to trust. I wanted to mention something small. The wall between our living rooms is thinner than it looks, and the bass from your speakers comes through pretty clearly at my desk and in the bedroom. During the day I do not notice it at all. It is only later in the evening, and mostly on weeknights, when I am up at five thirty the next morning. I am sure I make plenty of noise myself, so tell me if the coffee grinder is a problem. Would you mind turning the bass down after ten?

Thanks, neighbor,
Sam"""),
("Library room booking", """Hello,

Can we book the small meeting room on January 14 from 6 to 8 pm? We are a chess group of about ten people.

Thank you,
Sam Rivera"""),
("Website for the club", """Hi Dev,

I looked at the club website last night for the first time in months, and the front page still shows the 2024 schedule. Two people have told me they showed up on the wrong night because of it. The photos are fine, and the map is right. The contact form works too, because I tested it, but the messages go to Walt, who moved away in the summer. I can write new text for the front page and send you the dates for the whole spring in one file. I do not have the login, and I think you are the only one who does. It would be great if you could change the schedule and the contact address this week.

Thanks a lot,
Sam"""),
("Soccer registration", """Hi Coach Imani,

The kids had a wonderful fall season, and the last game was something to see. I started the spring registration on Sunday and got most of the way through. The form asks for a birth certificate upload and it keeps rejecting the file, first as a photo and then as a PDF. I tried a second browser and my phone with the same result. The fee goes up by $40 after the 15th, so I would rather not leave it until the last day. Could you take the form on paper at practice, or tell me who runs the site?

Sam"""),
]


def main():
    start, chunks = datetime(2026, 11, 9, 8, 12, tzinfo=timezone.utc), []
    for i, (subject, body) in enumerate(EMAILS):
        when = start + timedelta(days=i, hours=(i * 5) % 11, minutes=(i * 37) % 60)
        m = EmailMessage()
        m["From"], m["To"], m["Subject"], m["Date"] = ME, f"person{i + 1}@example.com", subject, format_datetime(when)
        m["X-Note"] = "synthetic sample email"
        m.set_content(body + "\n", cte="8bit")
        chunks.append(f"From sam@example.com {when:%a %b %d %H:%M:%S %Y}\n{m.as_string()}\n")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(chunks), encoding="utf-8")
    print(f"{len(EMAILS)} emails -> {OUT}")


if __name__ == "__main__":
    main()
