// SPDX-License-Identifier: GPL-3.0-or-later
// nn::ro modules (NROs) in a static recompilation: the game loads an NRO from its RomFS through ldr:ro at run time, but its
// code has to exist ahead of time. The boot code lifts each such NRO as a module at a fixed base, maps and registers it at start
// up, and records it here by build id; ldr:ro's MapManualLoadModuleMemory then answers with that base for an NRO buffer with the
// same build id (the game's own nn::ro code relocates and links the image there, as on the console).
#pragma once
#include <cstdint>

namespace nxrt::ro {

// data_off/data_size: the image's data segment (relocations and RELRO). The game's rtld finds the pre-mapped image at start up and
// protects its RELRO; ldr:ro makes the data segment writable again when the game maps the NRO, so nn::ro can relocate it.
void register_premapped(const uint8_t build_id[32], uint64_t base, uint64_t size, uint64_t data_off = 0, uint64_t data_size = 0);
bool find_premapped(const uint8_t build_id[32], uint64_t* base, uint64_t* size, uint64_t* data_off = nullptr, uint64_t* data_size = nullptr);

}  // namespace nxrt::ro
