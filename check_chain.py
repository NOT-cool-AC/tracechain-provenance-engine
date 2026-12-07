"""Diagnose blockchain setup. Run:  py check_chain.py"""
import os
from dotenv import load_dotenv
from web3 import Web3
from eth_account import Account

load_dotenv()
SEPOLIA = 11155111

url = os.getenv("WEB3_PROVIDER_URI", "")
addr = os.getenv("CONTRACT_ADDRESS", "").strip()
key = os.getenv("PRIVATE_KEY", "")

w3 = Web3(Web3.HTTPProvider(url))
ok = w3.is_connected()
print(f"1. Connected to node ........ {'YES' if ok else 'NO  -> WEB3_PROVIDER_URI is wrong'}")
if not ok:
    raise SystemExit

cid = w3.eth.chain_id
print(f"2. Chain id ................. {cid}  {'(Sepolia, good)' if cid == SEPOLIA else '(NOT Sepolia -> use a Sepolia URL from Alchemy)'}")

try:
    acct = Account.from_key(key if key.startswith("0x") else "0x" + key)
    bal = w3.from_wei(w3.eth.get_balance(acct.address), "ether")
    print(f"3. Wallet ................... {acct.address}")
    print(f"   Test ETH balance ......... {bal}  {'(OK)' if bal > 0 else '(ZERO -> get Sepolia test ETH from a faucet)'}")
except Exception as e:
    print(f"3. PRIVATE_KEY problem ...... {e}")

print(f"4. CONTRACT_ADDRESS ......... {addr or '(empty)'}")
try:
    code = w3.eth.get_code(Web3.to_checksum_address(addr))
    if len(code) > 0:
        print(f"   Contract code found ...... YES ({len(code)} bytes). Contract is fine.")
    else:
        print("   Contract code found ...... NO. That address has no contract on this network.")
        print("   -> Run: py scripts/deploy.py   then paste the printed contract address into .env")
except Exception as e:
    print(f"   Invalid address .......... {e}")
