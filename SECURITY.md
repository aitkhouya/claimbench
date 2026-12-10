# Security policy

claimbench ships a **deliberately vulnerable** lab. Run it on `127.0.0.1` only and never expose
it to a network. The Docker setup publishes a single port on `127.0.0.1` and runs the lab
container without any network interface.

The lab contains no real exploit payload: no command execution, no host file access, an
in-memory read-only SQLite table, and fictional `cbk_` canaries. The runner refuses any
non-loopback target.

To report a security problem in claimbench itself (for example a way for the lab to reach the
network or the host), please open a private security advisory on the repository rather than a
public issue.
