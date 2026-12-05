# encoding: utf-8
"""
HanZi Reference - 授权校验（明文模块，刻意不编译）
================================================================
作用：读取插件目录下的 license.json，用内置 RSA 公钥验签。
      验签通过（且未过期）→ 返回 1（已授权，插件启用）；
      没有证书 / 验签失败 / 已过期 → 返回 0（未授权，插件不启用）。

设计说明：
1. 与 Radical Reuse 使用**完全相同的一套密钥与算法**
   （RSA-2048 / SHA-256 / PKCS#1 v1.5），
   所以生成证书时，仍用你已有的 private_key.pem + sign_license.py，
   不需要另写 gen_key / sign_license。
2. 本文件刻意保持"明文"（不编译进 .so），
   方便你以后修改公钥或验签规则时，只改这一个文件即可，
   无需重新编译 .so。
3. 只用 Python 标准库（hashlib + 内置大整数运算），
   不依赖 pycryptodome，任何能跑 Glyphs 3.11 的机器都通用。
"""

import base64
import hashlib
import json
import os


# ---------------------------------------------------------------------------
# 零依赖 RSA / PKCS#1 v1.5 + SHA-256 验签（标准库实现）
# ---------------------------------------------------------------------------
def _der_tlv(data, i):
    """读取一个 DER TLV，返回 (tag, value_bytes, next_index)。"""
    tag = data[i]
    first = data[i + 1]
    if first < 0x80:
        length = first
        hdr = 2
    else:
        n = first & 0x7F
        length = int.from_bytes(data[i + 2:i + 2 + n], "big")
        hdr = 2 + n
    return tag, data[i + hdr:i + hdr + length], i + hdr + length


def _der_seq_items(value):
    """拆解一个 SEQUENCE 的内容为若干 (tag, value)。"""
    items = []
    i = 0
    while i < len(value):
        tag, v, i = _der_tlv(value, i)
        items.append((tag, v))
    return items


def _parse_rsa_public_key(pem):
    """从 SubjectPublicKeyInfo(PEM) 解析出 (n, e)。"""
    b64 = "".join(
        ln.strip() for ln in pem.splitlines()
        if ln and "-----" not in ln
    )
    der = base64.b64decode(b64)
    _, outer, _ = _der_tlv(der, 0)
    seq = _der_seq_items(outer)
    bitstring = seq[1][1]              # BIT STRING，首字节是未使用位数(0x00)
    _, rsa_val, _ = _der_tlv(bitstring[1:], 0)
    nums = _der_seq_items(rsa_val)     # INTEGER n, INTEGER e
    n = int.from_bytes(nums[0][1], "big", signed=False)
    e = int.from_bytes(nums[1][1], "big", signed=False)
    return n, e


# SHA-256 的 DigestInfo DER 前缀（PKCS#1 v1.5 规定）
_SHA256_DIGESTINFO_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def _rsa_verify_sha256(public_key_pem, message, signature):
    """校验 RSASSA-PKCS1-v1_5 / SHA-256 签名；成功 True，失败/异常一律 False。"""
    try:
        if isinstance(message, str):
            message = message.encode("utf-8")
        n, e = _parse_rsa_public_key(public_key_pem)
        k = (n.bit_length() + 7) // 8
        if len(signature) != k:
            return False
        s = int.from_bytes(signature, "big")
        if s >= n:
            return False
        em = pow(s, e, n).to_bytes(k, "big")
        t = _SHA256_DIGESTINFO_PREFIX + hashlib.sha256(message).digest()
        if k < len(t) + 11:
            return False
        expected = b"\x00\x01" + (b"\xff" * (k - len(t) - 3)) + b"\x00" + t
        diff = 0
        for a, b in zip(em, expected):
            diff |= a ^ b
        return diff == 0
    except Exception:
        return False


# ---------------------------------------------------------------------------
# 内置公钥
# ---------------------------------------------------------------------------
PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA2OywPojq8YfP4IOlMZv3
RFVXk9GVAskwiIo/AsSdQy3rQf1zXPTJaiJzjAyUSCEWfVOwKBxGlx9eQktmu9cN
pZlfYvqc/3UyhxtxC7+cadbzqdjBkySqyyhnGrUHoxq1EURpgAPWDu/qBF0xPv1t
MjJJyENxZsxFDzIn87xeuY4dx9IhOpbqxWd40/gB0Tk2ukDHwUwciP2VO8a2b1Ec
e+1s6twzlvb5zMwidUlIkQKhCvj+b1LUsBzS5hi+b6YU99SX2JkmWBNrMvDWQNbt
CRmJA9pnlabui5sRZIYuXKWlw/lwEyv7qOXhGyCRUfxJyq9sViZR3NKmsEqzvDmM
+wIDAQAB
-----END PUBLIC KEY-----"""


# ---------------------------------------------------------------------------
# 证书读取、有效期判断与总校验
# ---------------------------------------------------------------------------
def _read_license_file():
    """读取同目录的 license.json，返回 (payload_bytes, signature_bytes) 或 None。"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "license.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        payload_b64 = data.get("payload", "")
        sig_b64 = data.get("signature", "")
        if not payload_b64 or not sig_b64:
            return None
        return base64.b64decode(payload_b64), base64.b64decode(sig_b64)
    except Exception as e:
        print("[HanziLicense] 读取证书失败: %s" % e)
        return None


def _expires_ok(info):
    """有效期判断：缺失 / Never / none / forever / 永久 → 永久有效。"""
    exp = str(info.get("expires", "") or "").strip()
    if not exp or exp.lower() in ("never", "none", "forever", "无限期", "永久"):
        return True
    try:
        import datetime
        exp = exp.replace("/", "-").replace(".", "-")
        parts = exp.split("-")
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        return datetime.date.today() <= datetime.date(y, m, d)
    except Exception:
        return False


def _verify_license():
    """验签 + 有效期检查；通过返回 1，否则 0。"""
    lic = _read_license_file()
    if lic is None:
        return 0
    payload, signature = lic
    if not _rsa_verify_sha256(PUBLIC_KEY_PEM, payload, signature):
        print("[HanziLicense] 签名验证失败")
        return 0
    try:
        info = json.loads(payload.decode("utf-8"))
    except Exception as e:
        print("[HanziLicense] 证书内容解析失败: %s" % e)
        return 0
    if not _expires_ok(info):
        print("[HanziLicense] 证书已过期")
        return 0
    return 1


def get_license_level():
    """获取并缓存授权状态：1 = 已授权；0 = 未授权。"""
    if not hasattr(get_license_level, "_cached"):
        get_license_level._cached = _verify_license()
    return get_license_level._cached
