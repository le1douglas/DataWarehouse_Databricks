-- header_line keeps a byte order mark and a \r, and means something only when is_utf8
select
    sha2(files.content, 256) as content_hash,
    is_valid_utf8(files.content) as is_utf8,
    substring_index(decode(files.content, 'UTF-8'), '\n', 1) as header_line
from read_files(:path, format => 'binaryFile') as files
