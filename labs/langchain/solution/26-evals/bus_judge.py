"""A model checks the announcements of the bus stand against the timetable. Run with  python bus_judge.py"""
from langchain.chat_models import init_chat_model
from pydantic import BaseModel, Field

TIMETABLE = "The bus to Nashik leaves at 05:30, 09:00 and 14:20 from stand 3. On Sundays there is no bus at 05:30."
PROMPT = "Timetable: {timetable}\nAnnouncement: {announcement}\nDoes the announcement agree with the timetable?"


class Finding(BaseModel):
    """What the check of one announcement found."""
    agrees: bool = Field(description="true only if nothing in the announcement contradicts the timetable")
    mistake: str = Field(description="one short sentence: what is wrong, or: nothing")


checker = init_chat_model("openai:ai-chat", temperature=0).with_structured_output(Finding)
for announcement in ["The bus to Nashik leaves at 14:20 from stand 3.", "On Sunday the first bus to Nashik leaves at 05:30."]:
    print(announcement)
    print("   ", checker.invoke(PROMPT.format(timetable=TIMETABLE, announcement=announcement)))
