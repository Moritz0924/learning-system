
import os
import base64

import pytest
from cryptography.exceptions import InvalidTag

from backend.app.infrastructure.secret_cipher import EncryptedPayload
from backend.app.infrastructure.secret_cipher import SecretCipher


def test_encrypt_decrypt_round_trip():
    # Arrange：准备测试数据

    # 1. 生成 32 字节的随机 Master Key
    key_bytes = os.urandom(32)

    # 2. 转换成 Base64 字符串
    master_key_b64 = base64.b64encode(key_bytes).decode("ascii")

    # 3. 创建加密器
    cipher = SecretCipher(master_key_b64)

    # 4. 定义密钥引用（AAD）
    secret_ref = "test:api_key:001"

    # 5. 定义原始明文
    plaintext = "my-secret-api-key-123"

    # Act：执行加密和解密操作
    encrypted = cipher.encrypt(secret_ref, plaintext)
    decrypted = cipher.decrypt(secret_ref, encrypted)

    # Assert：验证解密后的明文与原始明文一致
    assert decrypted == plaintext


def test_decrypt_with_wrong_key_raises_invalid_tag():
    # Arrange: keep the payload and AAD unchanged; only the key differs.
    key_a = os.urandom(32)
    key_b = os.urandom(32)
    assert key_a != key_b
    cipher_a = SecretCipher(base64.b64encode(key_a).decode("ascii"))
    cipher_b = SecretCipher(base64.b64encode(key_b).decode("ascii"))
    secret_ref = "model_A"
    encrypted = cipher_a.encrypt(secret_ref, "stage44-wrong-key-test-value")

    # Act / Assert: authentication must reject the wrong key.
    with pytest.raises(InvalidTag):
        cipher_b.decrypt(secret_ref, encrypted)


def test_decrypt_tampered_ciphertext_raises_invalid_tag():
    # Arrange: flip one bit of the ciphertext and retain the original nonce.
    master_key_b64 = base64.b64encode(os.urandom(32)).decode("ascii")
    cipher = SecretCipher(master_key_b64)
    secret_ref = "model_A"
    encrypted = cipher.encrypt(secret_ref, "stage44-tampered-ciphertext-test-value")
    modified = bytearray(encrypted.ciphertext)
    modified[0] ^= 1
    tampered_ciphertext = bytes(modified)
    assert tampered_ciphertext != encrypted.ciphertext
    tampered_payload = EncryptedPayload(
        ciphertext=tampered_ciphertext,
        nonce=encrypted.nonce,
    )

    # Act / Assert: the original key and AAD must not authenticate altered data.
    with pytest.raises(InvalidTag):
        cipher.decrypt(secret_ref, tampered_payload)


def test_decrypt_with_aad_mismatch_raises_invalid_tag():
    # Arrange: retain the same cipher, ciphertext, and nonce.
    master_key_b64 = base64.b64encode(os.urandom(32)).decode("ascii")
    cipher = SecretCipher(master_key_b64)
    encrypted = cipher.encrypt("model_A", "stage44-aad-mismatch-test-value")

    # Act / Assert: changing only the reference must fail authentication.
    with pytest.raises(InvalidTag):
        cipher.decrypt("model_B", encrypted)
