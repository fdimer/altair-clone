# Altair 8800 clone

An Altair 8800 built from the MITS circuits on modern PCBs: an S-100 backplane and separate cards. Each card's
folder has its generator scripts, KiCad schematic and PCB, Gerbers, BOM and a README.

| Folder | Board |
|---|---|
| `backplane/` | S-100 backplane (ATX power, rail monitor header J11) |
| `cpu/` | 8080 CPU card (after MITS 880-101), 74123 clock |
| `mem/` | 16K static memory card, 8 x 6116 (after the 88-16MCS) |
| `sio/` | 2-port serial card (after the 88-2SIO) |
| `fp/` | front panel (after 880-104/105/106) with ATmega + VFD; `fp/face/` faceplate |
| `tap/` | bus tap card: the bus to the front panel's two ribbon cables, and its 7805s |

The MITS schematic scans used as references are not included.

## Licence

MIT, see [LICENSE](LICENSE). Built with Claude.
