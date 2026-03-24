package com.anycubic.nfcwriter

/**
 * Filament spool specification.
 * @param nozzleMin  Range-A minimum nozzle temperature (°C)
 * @param nozzleMax  Range-A maximum nozzle temperature (°C)
 * @param bedMin     Minimum bed temperature (°C)
 * @param bedMax     Maximum bed temperature (°C)
 */
data class SpoolSpecs(
    val type: String,
    val color: String,
    val nozzleMin: Int,
    val nozzleMax: Int,
    val bedMin: Int,
    val bedMax: Int,
    val diameter: Double = 1.75,
    val length: Int = 330,
    val weight: Int = 1000,
    val manufacturer: String = "AC",
)

/**
 * Represents the 45-page NTAG213 binary layout for an Anycubic ACE Pro filament tag.
 *
 * Data format (version 2):
 *   0x04       Format marker (0x7B) + version (0x65 = v2)
 *   0x05-0x07  SKU string (up to 12 chars)
 *   0x0A-0x0D  Manufacturer string ("AC" for Anycubic)
 *   0x0F-0x13  Filament type string (up to 20 chars)
 *   0x14       Color in ABGR (alpha=0xFF, blue, green, red)
 *   0x17-0x18  Speed range A (optional) + nozzle temp range A
 *   0x1D       Bed temp range
 *   0x1E       Diameter (mm×100, 2 bytes) + length in metres (2 bytes)
 *   0x1F       Weight in grams (2 bytes)
 *   0x27 [3]   Custom spool marker (0x4D)
 *
 * Multi-byte integers are stored little-endian (LSB first).
 * Strings are null-terminated ASCII padded with 0x00.
 *
 * Only pages 4–39 are written; pages 0–3 and 40–44 are managed by the tag hardware.
 */
class SpoolData {

    /** 45 pages × 4 bytes each, all initialised to zero. */
    val pages: Array<ByteArray> = Array(45) { ByteArray(4) }

    companion object {

        /** Canonical filament type names in display order. */
        val TYPES: List<String> = listOf(
            "PLA", "PLA+", "PLA High Speed", "PLA Matte", "PLA Silk",
            "PETG", "ASA", "ABS", "TPU", "PLA Luminous"
        )

        /**
         * Default temperature presets per type.
         * IntArray layout: [nozzleMin, nozzleMax, bedMin, bedMax]
         */
        val PRESETS: Map<String, IntArray> = mapOf(
            "PLA"            to intArrayOf(190, 230, 50,  60),
            "PLA+"           to intArrayOf(190, 230, 50,  60),
            "PLA High Speed" to intArrayOf(190, 260, 50,  60),
            "PLA Matte"      to intArrayOf(210, 230, 50,  60),
            "PLA Silk"       to intArrayOf(215, 230, 50,  60),
            "PETG"           to intArrayOf(220, 260, 70,  90),
            "ASA"            to intArrayOf(240, 280, 90, 110),
            "ABS"            to intArrayOf(240, 280, 80, 100),
            "TPU"            to intArrayOf(210, 250, 30,  60),
            "PLA Luminous"   to intArrayOf(190, 230, 35,  45),
        )

        private val SKUS: Map<String, String> = mapOf(
            "PLA"            to "AHPLBK-101",
            "PLA+"           to "AHPLPBK-102",
            "PLA High Speed" to "AHHSBK-102",
            "PLA Matte"      to "HYGBK-101",
            "PLA Silk"       to "HSCWH-101",
            "PETG"           to "HPEBK-103",
            "ASA"            to "HASBK-101",
            "ABS"            to "HABBK-102",
            "TPU"            to "HTPBK-101",
            "PLA Luminous"   to "HFGBL-101",
        )
    }

    // ── Low-level page helpers ─────────────────────────────────────────────

    private fun writeByte(page: Int, index: Int, value: Int) {
        pages[page][index] = (value and 0xFF).toByte()
    }

    /**
     * Write a 16-bit unsigned value little-endian (LSB at [page][index]).
     * Wraps to the next page if index == 3.
     */
    private fun writeInt16(page: Int, index: Int, value: Int) {
        writeByte(page, index, value and 0xFF)
        val high = (value ushr 8) and 0xFF
        if (index == 3) writeByte(page + 1, 0, high)
        else            writeByte(page, index + 1, high)
    }

    /**
     * Write a null-terminated ASCII string starting at [startPage].
     * Maximum 20 characters; remaining bytes in the region stay 0x00.
     */
    private fun writeString(startPage: Int, text: String) {
        text.take(20).forEachIndexed { i, ch ->
            writeByte(startPage + i / 4, i % 4, ch.code)
        }
    }

    /**
     * Write a #RRGGBB colour as ABGR bytes (alpha=0xFF) at [page].
     * Silently ignores blank or malformed strings.
     */
    private fun writeColor(page: Int, hexColor: String) {
        if (hexColor.isBlank()) return
        val hex = hexColor.trimStart('#')
        if (hex.length < 6) return
        val r = hex.substring(0, 2).toIntOrNull(16) ?: return
        val g = hex.substring(2, 4).toIntOrNull(16) ?: return
        val b = hex.substring(4, 6).toIntOrNull(16) ?: return
        writeByte(page, 0, 0xFF)
        writeByte(page, 1, b)
        writeByte(page, 2, g)
        writeByte(page, 3, r)
    }

    // ── Public API ─────────────────────────────────────────────────────────

    /** Encode [specs] into the page array ready for writing to an NTAG213 tag. */
    fun setSpoolSpecs(specs: SpoolSpecs) {
        // Static header
        writeByte(0x04, 0, 0x7B)
        writeByte(0x04, 2, 0x65)   // Format version 2
        writeByte(0x27, 3, 0x4D)   // Custom spool marker

        // Identity
        writeString(0x05, SKUS.getOrDefault(specs.type, "AHPLBK-101"))
        writeString(0x0A, specs.manufacturer)
        writeString(0x0F, specs.type)

        // Color (stored as ABGR)
        writeColor(0x14, specs.color)

        // Speed range A (left as zero — not needed for standard filaments)
        writeInt16(0x17, 0, 0)
        writeInt16(0x17, 2, 0)

        // Nozzle temperature range A
        writeInt16(0x18, 0, specs.nozzleMin)
        writeInt16(0x18, 2, specs.nozzleMax)

        // Bed temperature
        writeInt16(0x1D, 0, specs.bedMin)
        writeInt16(0x1D, 2, specs.bedMax)

        // Physical properties
        writeInt16(0x1E, 0, (specs.diameter * 100).toInt())
        writeInt16(0x1E, 2, specs.length)
        writeInt16(0x1F, 0, specs.weight)
    }
}
