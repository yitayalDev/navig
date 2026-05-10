package com.uog.uog_navigator

import android.content.Intent
import android.speech.RecognizerIntent
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity: FlutterActivity() {
    private val CHANNEL = "android.speech.recognizer"
    private val RECOGNIZER_REQUEST_CODE = 1001

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "recognize" -> {
                    val language = call.argument<String>("language") ?: "en-US"
                    startSpeechRecognition(language, result)
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun startSpeechRecognition(language: String, result: MethodChannel.Result) {
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, language)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
        }
        
        try {
            startActivityForResult(intent, RECOGNIZER_REQUEST_CODE)
            pendingResult = result
        } catch (e: Exception) {
            result.error("UNAVAILABLE", "Speech recognition not available", null)
        }
    }

    private var pendingResult: MethodChannel.Result? = null

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        
        if (requestCode == RECOGNIZER_REQUEST_CODE) {
            if (resultCode == RESULT_OK && data != null) {
                val matches = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                if (!matches.isNullOrEmpty()) {
                    val results = matches.map { mapOf("text" to it) }
                    pendingResult?.success(results)
                } else {
                    pendingResult?.success(emptyList<Any>())
                }
            } else {
                pendingResult?.success(emptyList<Any>())
            }
            pendingResult = null
        }
    }
}