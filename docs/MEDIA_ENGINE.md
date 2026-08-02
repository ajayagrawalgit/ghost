# Media Understanding Engine

The Media Understanding Engine is the Phase 2 perception subsystem. It converts a WhatsApp text or uploaded media payload into one immutable `UnifiedMessage`; it never decides whether a notification should be sent, important, safe, or relevant.

## Flow

`input detection → media parsing → OCR/STT → normalization → language detection → metadata → UnifiedMessage`

`POST /api/v1/media/text` accepts JSON text. `POST /api/v1/media/parse` accepts a multipart `file` plus optional message identifiers and timestamp. Image, voice, PDF, vCard/contact, and unknown uploads are supported. Location messages are represented through the service's typed `LocationInfo` input; sticker details are stored under metadata without introducing routing behavior.

OCR (`TesseractOCR`, `EasyOCR`, `MockOCR`) and STT (`WhisperSTT`, `FasterWhisperSTT`, `MockSTT`) use injectable interfaces. The default configuration is local and dependency-free. Missing optional libraries, unreadable images, malformed PDFs, and missing audio return deterministic empty extraction with warnings rather than raising exceptions.

The checksum is SHA-256 over a canonical JSON serialization of the normalized message payload. Timing reports are deliberately excluded, so repeated parses of the same incoming data have the same checksum. The engine uses no cloud APIs and never downloads model weights.

## Development

Install the project dependencies (including `python-multipart` for the multipart endpoint) and run `pytest`. Optional OCR/STT packages may be installed locally and supplied through constructor injection. No optional package is needed for test fixtures or fallback behavior.
