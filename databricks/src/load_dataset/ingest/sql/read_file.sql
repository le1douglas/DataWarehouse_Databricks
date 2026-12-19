-- the file's bytes, which ingest checks before reading them as csv: one row per file at :path
-- - fails with CF_PATH_DOES_NOT_EXIST_FOR_READ_FILES when nothing is there
-- - header_line: the first line, as written, a byte order mark and a \r included. meaningful only when is_utf8
select
    sha2(files.content, 256) as content_hash,
    is_valid_utf8(files.content) as is_utf8,
    substring_index(decode(files.content, 'UTF-8'), '\n', 1) as header_line
from read_files(:path, format => 'binaryFile') as files
