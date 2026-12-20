# Storage in bytes

Measurements are taken on the project volume. The initial repository preflight observed 123,367,088,128 bytes free on 2026-12-20. Later values may include other disk activity. The acquisition reserve is 30,000,000,000 bytes. Original source archives are retained. No image cache or resized copy is planned.

|ID|Before download|Bytes needed at download|Before extraction|Staging allowance|After placement|
|---|---:|---:|---:|---:|---:|
|H4|150939836416|12574595286|134413959168|13079723304|120862220288|
|RDD20|119097671680|1472626254|116765245440|586073615|116212301824|
|WET|120816988160|290505592|120345300992|299333225|120050495488|
|COC|116206436352|1590596178|114365321216|1612249871|112756563968|
|IT|120045256704|193459929|119618695168|209656677|119418003456|
|BN|119418941440|158819170|119262695424|157315938|119105474560|

Archive payload progress 16,499,445,858. Placed extracted bytes 15,797,556,086. Local data directory logical bytes 32,308,614,679, including manifests, logs and any reserved partial file lengths. Free at report time 112,755,351,552. Headroom above safety reserve 82,755,351,552.

On 2026-12-20 H4 resumed from 221,249,536 previously written bytes. The download allowance in the table covers its remaining payload. The full archive size is in 03. Byte counts exclude HTTP overhead, metadata traffic and network retries.

A range download preallocates its file. Use received_bytes rather than its apparent length. Future environments, checkpoints, logs and temporary work may require another 25 GB as a planning estimate. Check free space again before those phases.
