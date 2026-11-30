# AI Disclosure
Cohen Hutto
cch0235
CSCE4350


AI was used in the creation of this project.
Claude Sonnet 5.5 Medium Effort
Prompts:
1. "I need you to create and implement a basic persistent key-value store that supports SET and GET commands using append-only storage. I want you to use Python,
and it will run on WSL. Project requirements include: Command-Line Interface
Accept user input on STDIN and output on STDOUT in the form of simple commands:
Basic: SET <key> <value> (Stores a value), GET <key> (Retrieves a value), EXIT (Gracefully closes the program)
Deletion & Existence: DEL <key> (Removes a key), EXISTS <key> (Checks if a key exists)
Multi-ops: MSET <k1> <v1> ... (Sets multiple key-value pairs at once), MGET <k1> <k2> ... (Retrieves multiple keys at once)
Expiration: EXPIRE <key> <seconds> (Sets a time-to-live for a key), TTL <key> (Gets the remaining time-to-live)
Range queries: RANGE <start> <end> (Retrieves keys within a lexicographical range)
Transactions: BEGIN (Starts a transaction block), COMMIT (Saves the block to disk), ABORT (Rolls back the block)
Hashes: HSET <hash> <key> <value> (Sets a field in a hash map), HGET <hash> <key> (Gets a hash field), HGETALL <hash> (Gets all fields in a hash)
Lists: LPUSH <key> <value> (Prepends to a list), RPUSH <key> <value> (Appends to a list), LRANGE <key> <start> <stop> (Returns a range of elements from a list)
Counters: INCR <key> (Increments a numeric key), DECR <key> (Decrements a numeric key)
Management: FLUSHDB (Deletes all keys and empties the database)
Persistence
All writes must be persisted to disk immediately using append-only writes to a file named data.db.
Data must remain consistent after restarting the program.
On startup, replay the log to rebuild the in-memory index.
Indexing
Implement your own in-memory index structure to store key-value pairs.
You may choose a simple design (e.g., an array or linked list scanned linearly).
Do not rely on built-in dictionary/map types from your language’s standard library.
Ensure that “last write wins” semantics are enforced (the latest SET for a key replaces any previous value).
Code Quality
Code should be organized and modular.
Comment your code where appropriate.
Follow linting and formatting standards for your chosen language.
Testing: The project must include test files to validate functionality internally.
Project CI: Set up GitHub Actions and code linting on your repository.
Blackbox Testing
Your implementation must function with the provided blackbox tester: Gradebot
You will have to ensure the program runs in a terminal/command prompt.
You will have to set the test suite (project), the work directory, and the command to run your database,.
The tester will interact with your CLI by piping in a sequence of commands.
No manual input should be required for automated testing.
Git Version Control
Use Git to track your progress and commits throughout development. Ensure the commit matches the submission.
Tag the final working version of your code with project."

2. "Help me with running ruff and pytest"
3. -Pasted ruff and pytest results-
4. "How do I implement the .github/workflows/ci.yml, as it is required by the project"
