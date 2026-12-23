\# Day 8 - Database and Memory Management



\## Tasks Completed



1\. Verified conversation deletion using the

&#x20;  POST /chat/clear API endpoint.



2\. Confirmed that the conversation record

&#x20;  is deleted from Supabase.



3\. Verified CASCADE DELETE behavior.

&#x20;  Associated messages are also deleted

&#x20;  when the parent conversation is deleted.



4\. Verified conversation history limit.



\## Memory Management



\- Complete conversation history is stored

&#x20; permanently in Supabase.

\- AURA sends only the latest 20 messages

&#x20; as context to the AI model.

\- Older messages remain stored in the database.



\## Concepts Learned



\- Cascade Delete

\- Foreign Key Relationships

\- Persistent Memory

\- Context Window Management

\- Database CRUD Operations

