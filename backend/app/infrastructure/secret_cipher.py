import base64
import binascii
import os
from dataclasses import dataclass
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

@dataclass(frozen = True)#数据类，创造后不能再赋值
class EncryptedPayload:
    ciphertext:bytes
    nonce:bytes

class SecretCipher:
    def __init__(self, master_key_b64: str) -> None:
        #解码base64
        try:
            key = base64.b64decode(
                master_key_b64,
                altchars =b"-_",
                validate = True
            )
        except (binascii.Error, ValueError) as exc:
            raise ValueError(
                "Master key 不是合法的base64编码字符串"
            )from exc
        #验证AES-256位密钥长度
        if len(key)!=32:
            raise ValueError(
                "Master key 必须是32字节的AES-256位密钥"
            )
        #初始化加密器
        self._aesgcm = AESGCM(key)
    
    def encrypt(
        self,
        secret_ref:str,
        plaintext:str,
    )->EncryptedPayload:
        #生成随机nonce
        nonce = os.urandom(12)
        #将明文转换为字节
        data = plaintext.encode("utf-8")
        #secref_ref转化为AAD
        aad = secret_ref.encode("utf-8")
        #调用AESGCM.encrypt()方法进行加密
        ciphertext = self._aesgcm.encrypt(nonce, data, aad)

        return EncryptedPayload(
            ciphertext=ciphertext,
            nonce=nonce
        )
    def decrypt(
        self,
        secret_ref:str,
        payload:EncryptedPayload
    )->str:
        nonce = payload.nonce
        ciphertext = payload.ciphertext
        aad = secret_ref.encode("utf-8")
        #调用AESGCM.decrypt()方法进行解密
        plaintext = self._aesgcm.decrypt(nonce, ciphertext, aad)
        return plaintext.decode("utf-8")