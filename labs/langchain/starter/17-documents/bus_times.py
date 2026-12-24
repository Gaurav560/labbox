"""A bus timetable, cut into pieces in two ways. Run with  python bus_times.py"""
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

timetable = Document(page_content="""Buses to the Lasalgaon market

On working days the bus leaves at 6:10, at 9:40 and at 14:20. The ride takes 35 minutes.
On market days there is one more bus at 4:50. It is often full, so come early.""", metadata={"source": "bus.txt"})

for overlap in (0, 20):
    splitter = RecursiveCharacterTextSplitter(chunk_size=60, chunk_overlap=overlap, add_start_index=True)
    print(f"at most 60 characters, overlap {overlap}:")
    for piece in splitter.split_documents([timetable]):
        print(f"  {piece.metadata['start_index']:3}  {piece.page_content!r}")
