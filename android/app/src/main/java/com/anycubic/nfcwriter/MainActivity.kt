package com.anycubic.nfcwriter

import android.app.PendingIntent
import android.content.Intent
import android.graphics.Color
import android.nfc.NfcAdapter
import android.nfc.Tag
import android.nfc.tech.MifareUltralight
import android.os.Build
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.anycubic.nfcwriter.databinding.ActivityMainBinding

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding

    private var nfcAdapter: NfcAdapter? = null
    private lateinit var pendingIntent: PendingIntent
    private var isWaitingForTag = false

    // ── Lifecycle ──────────────────────────────────────────────────────────

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        setupNfc()
        setupSpinner()
        setupColorPreview()

        binding.btnWrite.setOnClickListener {
            if (isWaitingForTag) cancelWaiting() else startWaiting()
        }
    }

    override fun onResume() {
        super.onResume()
        nfcAdapter?.enableForegroundDispatch(this, pendingIntent, null, null)
    }

    override fun onPause() {
        super.onPause()
        nfcAdapter?.disableForegroundDispatch(this)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (!isWaitingForTag) return
        val action = intent.action ?: return
        if (action !in listOf(
                NfcAdapter.ACTION_TAG_DISCOVERED,
                NfcAdapter.ACTION_TECH_DISCOVERED,
                NfcAdapter.ACTION_NDEF_DISCOVERED)) return

        val tag: Tag? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent.getParcelableExtra(NfcAdapter.EXTRA_TAG, Tag::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent.getParcelableExtra(NfcAdapter.EXTRA_TAG)
        }
        tag?.let { writeTag(it) }
    }

    // ── NFC setup ──────────────────────────────────────────────────────────

    private fun setupNfc() {
        nfcAdapter = NfcAdapter.getDefaultAdapter(this)
        when {
            nfcAdapter == null -> {
                setStatus("This device does not support NFC.", StatusType.ERROR)
                binding.btnWrite.isEnabled = false
            }
            !nfcAdapter!!.isEnabled -> {
                setStatus("NFC is disabled — enable it in Settings → Connected devices → NFC.",
                    StatusType.ERROR)
            }
        }
        pendingIntent = PendingIntent.getActivity(
            this, 0,
            Intent(this, javaClass).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_MUTABLE
        )
    }

    // ── Write logic ────────────────────────────────────────────────────────

    private fun startWaiting() {
        if (buildSpecs() == null) return
        isWaitingForTag = true
        binding.btnWrite.text = getString(R.string.btn_cancel)
        setStatus(getString(R.string.status_waiting), StatusType.WAITING)
    }

    private fun cancelWaiting() {
        isWaitingForTag = false
        binding.btnWrite.text = getString(R.string.btn_write)
        clearStatus()
    }

    private fun writeTag(tag: Tag) {
        val specs = buildSpecs() ?: return

        val mu = MifareUltralight.get(tag)
        if (mu == null) {
            isWaitingForTag = false
            binding.btnWrite.text = getString(R.string.btn_write)
            setStatus("Incompatible tag — place an NTAG213 sticker.", StatusType.ERROR)
            return
        }

        val spoolData = SpoolData().also { it.setSpoolSpecs(specs) }

        binding.btnWrite.isEnabled = false
        setStatus("Writing…", StatusType.WAITING)

        // NFC I/O blocks; must run off the main thread.
        Thread {
            val result = runCatching {
                mu.connect()
                try {
                    for (page in 4..39) {
                        mu.writePage(page, spoolData.pages[page])
                    }
                } finally {
                    runCatching { mu.close() }
                }
            }
            runOnUiThread {
                binding.btnWrite.isEnabled = true
                isWaitingForTag = false
                binding.btnWrite.text = getString(R.string.btn_write)
                if (result.isSuccess) {
                    setStatus(getString(R.string.status_success), StatusType.SUCCESS)
                } else {
                    setStatus("Write failed: ${result.exceptionOrNull()?.message}",
                        StatusType.ERROR)
                }
            }
        }.start()
    }

    private fun buildSpecs(): SpoolSpecs? {
        val type  = binding.spinnerType.selectedItem?.toString() ?: return null
        val raw   = binding.editColor.text.toString().trim()
        val color = if (raw.startsWith("#")) raw else "#$raw"
        val nMin  = binding.editNozzleMin.text.toString().toIntOrNull()
        val nMax  = binding.editNozzleMax.text.toString().toIntOrNull()
        val bMin  = binding.editBedMin.text.toString().toIntOrNull()
        val bMax  = binding.editBedMax.text.toString().toIntOrNull()

        return if (nMin != null && nMax != null && bMin != null && bMax != null) {
            SpoolSpecs(type = type, color = color,
                nozzleMin = nMin, nozzleMax = nMax, bedMin = bMin, bedMax = bMax)
        } else {
            setStatus("Please fill in all temperature fields.", StatusType.ERROR)
            null
        }
    }

    // ── UI helpers ─────────────────────────────────────────────────────────

    private fun setupSpinner() {
        val types = SpoolData.TYPES
        binding.spinnerType.adapter = ArrayAdapter(
            this, android.R.layout.simple_spinner_dropdown_item, types)
        binding.spinnerType.onItemSelectedListener =
            object : AdapterView.OnItemSelectedListener {
                override fun onItemSelected(
                    parent: AdapterView<*>, view: View?, pos: Int, id: Long) {
                    loadPreset(types[pos])
                }
                override fun onNothingSelected(parent: AdapterView<*>) {}
            }
    }

    private fun loadPreset(type: String) {
        SpoolData.PRESETS[type]?.let { p ->
            binding.editNozzleMin.setText(p[0].toString())
            binding.editNozzleMax.setText(p[1].toString())
            binding.editBedMin.setText(p[2].toString())
            binding.editBedMax.setText(p[3].toString())
        }
    }

    private fun setupColorPreview() {
        binding.editColor.addTextChangedListener(object : TextWatcher {
            override fun afterTextChanged(s: Editable?) = refreshColorPreview()
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
        })
        binding.editColor.setText("#E10600")
    }

    private fun refreshColorPreview() {
        val raw = binding.editColor.text.toString().trim()
        val hex = if (raw.startsWith("#")) raw else "#$raw"
        val color = try { Color.parseColor(hex) } catch (_: Exception) { Color.LTGRAY }
        binding.colorPreview.setBackgroundColor(color)
    }

    private enum class StatusType { SUCCESS, ERROR, WAITING }

    private fun setStatus(msg: String, type: StatusType) {
        binding.tvStatus.text = msg
        binding.tvStatus.setTextColor(ContextCompat.getColor(this, when (type) {
            StatusType.SUCCESS -> R.color.status_success
            StatusType.ERROR   -> R.color.status_error
            StatusType.WAITING -> R.color.status_waiting
        }))
    }

    private fun clearStatus() {
        binding.tvStatus.text = ""
    }
}
