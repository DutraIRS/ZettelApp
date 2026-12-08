package com.dutrairs.zettelapp.core

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * API keys, for Python's core.secrets (platforms/android.py calls these through Chaquopy).
 *
 * Each value is encrypted with an AES-GCM key that lives in the Android Keystore and never
 * leaves it; only the ciphertext reaches the app's private preferences, which are left out of
 * backups (res/xml/backup_rules.xml), since a restored copy could not be read without the key.
 */
object Secrets {
    private const val KEY_ALIAS = "zettelapp-secrets"
    private const val PREFS = "secrets"
    private const val TAG_BITS = 128

    private lateinit var prefs: SharedPreferences

    fun init(context: Context) {
        prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    }

    @JvmStatic
    fun available(): Boolean = ::prefs.isInitialized

    @JvmStatic
    fun set(name: String, value: String) {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val sealed = cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8))
        prefs.edit().putString(name, Base64.encodeToString(sealed, Base64.NO_WRAP)).apply()
    }

    /** The secret, or null when there is none or it can no longer be read (the key is gone). */
    @JvmStatic
    fun get(name: String): String? {
        val stored = prefs.getString(name, null) ?: return null
        return try {
            val sealed = Base64.decode(stored, Base64.NO_WRAP)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(TAG_BITS, sealed, 0, 12))
            String(cipher.doFinal(sealed, 12, sealed.size - 12), Charsets.UTF_8)
        } catch (e: Exception) {
            null
        }
    }

    @JvmStatic
    fun delete(name: String) {
        prefs.edit().remove(name).apply()
    }

    /** Remove every secret whose name starts with [prefix]; how many there were. */
    @JvmStatic
    fun deleteAll(prefix: String): Int {
        val doomed = prefs.all.keys.filter { it.startsWith(prefix) }
        prefs.edit().apply { doomed.forEach(::remove) }.apply()
        return doomed.size
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return generator.generateKey()
    }
}
