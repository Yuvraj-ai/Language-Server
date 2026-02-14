import json
import logging
import sys

LOG_FILE = "/tmp/language-server.log"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.DEBUG,
    format="[cclsp] %(message)s",
)
logger = logging.getLogger("cclsp")


# ---------------------------------------------------------------------------
# JSON-RPC over stdio: reading and writing messages
# ---------------------------------------------------------------------------

def read_message(stream=None):
    """Read a single LSP message from stdin.

    LSP messages are framed as:
        Content-Length: <length>\r\n
        \r\n
        <JSON body of exactly <length> bytes>
    """
    if stream is None:
        stream = sys.stdin.buffer

    # Read headers until we hit the blank line (\r\n\r\n)
    content_length = -1
    while True:
        line = stream.readline()
        if not line:
            # EOF — client disconnected
            return None

        line_str = line.decode("ascii").strip()
        if line_str == "":
            # Blank line signals end of headers
            break

        if line_str.lower().startswith("content-length:"):
            content_length = int(line_str.split(":", 1)[1].strip())

    if content_length < 0:
        raise ValueError("Missing Content-Length header")

    # Read exactly content_length bytes for the body
    body = stream.read(content_length)
    if len(body) < content_length:
        raise ValueError(
            f"Expected {content_length} bytes, got {len(body)}"
        )

    return json.loads(body.decode("utf-8"))


def send_message(msg, stream=None):
    """Write a JSON-RPC message to stdout with the LSP header."""
    if stream is None:
        stream = sys.stdout.buffer

    body = json.dumps(msg).encode("utf-8")
    header = f"Content-Length: {len(body)}\r\n\r\n"
    stream.write(header.encode("ascii"))
    stream.write(body)
    stream.flush()


def send_response(request_id, result):
    """Send a JSON-RPC success response."""
    send_message({
        "jsonrpc": "2.0",
        "id": request_id,
        "result": result,
    })


def send_error(request_id, code, message):
    """Send a JSON-RPC error response."""
    send_message({
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {
            "code": code,
            "message": message,
        },
    })


# ---------------------------------------------------------------------------
# Document store — keeps track of open document contents
# ---------------------------------------------------------------------------

documents: dict[str, str] = {}

# Phrases to scan for and their diagnostic feedback
DIAGNOSTIC_RULES = [
    {
        "phrase": "Watching a Video",
        "severity": 2,  # Warning
        "message": "It's much better to learn by doing! Try Coding Challenges instead.",
    },
    {
        "phrase": "Coding Challenges",
        "severity": 4,  # Hint
        "message": "This is the way!",
    },
]


# ---------------------------------------------------------------------------
# Diagnostics
# ---------------------------------------------------------------------------

def compute_diagnostics(text):
    """Scan document text for known phrases and return LSP Diagnostic objects."""
    diagnostics = []
    lines = text.split("\n")

    for line_num, line in enumerate(lines):
        for rule in DIAGNOSTIC_RULES:
            phrase = rule["phrase"]
            # Find all occurrences of the phrase in this line (case-insensitive)
            lower_line = line.lower()
            lower_phrase = phrase.lower()
            start = 0
            while True:
                idx = lower_line.find(lower_phrase, start)
                if idx == -1:
                    break
                diagnostics.append({
                    "range": {
                        "start": {"line": line_num, "character": idx},
                        "end": {"line": line_num, "character": idx + len(phrase)},
                    },
                    "severity": rule["severity"],
                    "source": "cclsp",
                    "message": rule["message"],
                })
                start = idx + 1

    return diagnostics


def publish_diagnostics(uri):
    """Compute and send diagnostics for the given document."""
    text = documents.get(uri, "")
    diagnostics = compute_diagnostics(text)
    logger.info("Publishing %d diagnostic(s) for %s", len(diagnostics), uri)

    send_message({
        "jsonrpc": "2.0",
        "method": "textDocument/publishDiagnostics",
        "params": {
            "uri": uri,
            "diagnostics": diagnostics,
        },
    })


# ---------------------------------------------------------------------------
# LSP method handlers
# ---------------------------------------------------------------------------

def handle_initialize(params):
    """Handle the 'initialize' request.

    Returns an InitializeResult with our server capabilities.
    """
    client_info = params.get("clientInfo", {})
    client_name = client_info.get("name", "Unknown")
    client_version = client_info.get("version", "")
    if client_version:
        logger.info("Connected to: %s %s", client_name, client_version)
    else:
        logger.info("Connected to: %s", client_name)

    return {
        "capabilities": {
            "textDocumentSync": 1,  # Full sync
            "completionProvider": {},
        },
        "serverInfo": {
            "name": "cclsp",
            "version": "0.1.0",
        },
    }


def handle_initialized(params):
    """Handle the 'initialized' notification.

    No response is sent for notifications.
    """
    logger.info("Client confirmed initialization")


def handle_did_open(params):
    """Handle 'textDocument/didOpen' notification.

    The client sends this when a document is opened. The params contain
    a TextDocumentItem with uri, languageId, version, and full text.
    """
    text_document = params["textDocument"]
    uri = text_document["uri"]
    text = text_document["text"]

    documents[uri] = text

    logger.info("Opened: %s", uri)
    logger.info(text)
    publish_diagnostics(uri)


def handle_did_change(params):
    """Handle 'textDocument/didChange' notification.

    With Full sync (TextDocumentSyncKind=1), each content change event
    contains the entire new document text.
    """
    uri = params["textDocument"]["uri"]

    for change in params["contentChanges"]:
        # Full sync: change has only 'text', no 'range'
        documents[uri] = change["text"]

    logger.info("Changed: %s", uri)
    logger.info(documents[uri])
    publish_diagnostics(uri)


def handle_completion(params):
    """Handle 'textDocument/completion' request.

    Returns a list of CompletionItems. We look at what the user has typed
    so far on the current line (up to the cursor) and filter our completion
    items to those whose label matches the prefix.
    """
    uri = params["textDocument"]["uri"]
    line = params["position"]["line"]
    character = params["position"]["character"]

    text = documents.get(uri, "")
    lines = text.split("\n")

    # Extract the word prefix the user is currently typing
    current_line = lines[line] if line < len(lines) else ""
    prefix = current_line[:character]

    # Walk backwards to find the start of the current word
    word_start = len(prefix)
    while word_start > 0 and prefix[word_start - 1].isalpha():
        word_start -= 1
    current_word = prefix[word_start:]

    logger.info(
        "Completion at line %d, col %d, prefix: '%s'", line, character, current_word
    )

    # Our available completions
    all_items = [
        {
            "label": "CodingChallenges",
            "kind": 1,  # Text
            "detail": "Coding Challenges by John Crickett",
            "documentation": "Build real-world projects to learn by doing!",
        },
    ]

    # Filter to items matching what the user has typed so far
    if current_word:
        items = [
            item for item in all_items
            if item["label"].lower().startswith(current_word.lower())
        ]
    else:
        items = all_items

    return items


# ---------------------------------------------------------------------------
# Main server loop
# ---------------------------------------------------------------------------

def serve():
    """Main loop: read messages from stdin, dispatch, respond."""
    logger.info("CC LSP is running")

    initialized = False

    while True:
        try:
            message = read_message()
        except Exception as e:
            logger.error("Failed to read message: %s", e)
            break

        if message is None:
            logger.info("Client disconnected (EOF)")
            break

        method = message.get("method")
        request_id = message.get("id")  # None for notifications
        params = message.get("params", {})

        logger.info("Received method: %s", method)

        if method == "initialize":
            if initialized:
                send_error(request_id, -32600, "Server already initialized")
                continue
            result = handle_initialize(params)
            send_response(request_id, result)
            logger.info("Sent the reply")
            initialized = True

        elif method == "initialized":
            handle_initialized(params)

        elif method == "textDocument/didOpen":
            handle_did_open(params)

        elif method == "textDocument/didChange":
            handle_did_change(params)

        elif method == "textDocument/completion":
            result = handle_completion(params)
            send_response(request_id, result)

        elif method == "shutdown":
            logger.info("Shutting down")
            send_response(request_id, None)
            initialized = False

        elif method == "exit":
            logger.info("Exiting")
            sys.exit(0)

        elif not initialized:
            # Any request before initialize should get an error
            if request_id is not None:
                send_error(request_id, -32002, "Server not initialized")

        else:
            # Unknown method — if it's a request, send method-not-found
            if request_id is not None:
                logger.warning("Unknown method: %s", method)
                send_error(request_id, -32601, f"Method not found: {method}")
            else:
                logger.debug("Ignoring unknown notification: %s", method)


def main():
    serve()


if __name__ == "__main__":
    main()
