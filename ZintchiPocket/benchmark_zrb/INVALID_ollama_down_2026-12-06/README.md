# INVALID — not used in any comparison

At 05:55 UTC the session worker restarted and the local Ollama server was gone.
The queue started anyway and every model call failed, so each run "finished" in about one second with empty answers.
These files are kept unmodified as a record. They are excluded from all analysis.
The queue now checks Ollama before each run and verifies every record afterwards.
