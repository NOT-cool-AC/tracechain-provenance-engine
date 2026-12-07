"""Deploy ContentRegistry to Sepolia and save CONTRACT_ADDRESS into .env.   Run:  py scripts/deploy.py"""
import json
import os
import re
import sys
import time

import solcx
from web3 import Web3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
SOLC_VERSION = "0.8.19"


def compile_contract():
    print(f"Preparing Solidity compiler (v{SOLC_VERSION})...")
    solcx.install_solc(SOLC_VERSION)
    print("Compiling ContentRegistry.sol...")
    with open(os.path.join(ROOT, "contracts", "ContentRegistry.sol"), "r") as f:
        source = f.read()
    compiled = solcx.compile_source(source, output_values=["abi", "bin"], solc_version=SOLC_VERSION,
                                    optimize=True, optimize_runs=200)  # smaller code = cheaper to store
    key = next(k for k in compiled if k.endswith(":ContentRegistry"))
    abi, bytecode = compiled[key]["abi"], compiled[key]["bin"]
    if not bytecode:
        raise RuntimeError("Compiler produced empty bytecode.")
    os.makedirs(os.path.join(ROOT, "abi"), exist_ok=True)
    with open(os.path.join(ROOT, "abi", "ContentRegistry.json"), "w") as f:
        json.dump(abi, f, indent=2)
    return abi, bytecode


def deploy_contract(w3, private_key, abi, bytecode):
    """Returns (address, tx_hash, gas_used). Raises with a clear message if anything fails."""
    account = w3.eth.account.from_key(private_key)
    contract = w3.eth.contract(abi=abi, bytecode=bytecode)
    base_fee = w3.eth.get_block("latest")["baseFeePerGas"]
    tip = w3.to_wei(1, "gwei")

    # No 'gas' given: web3 asks the node to ESTIMATE it. If the deploy would fail, this raises
    # before anything is sent, so no test ETH is spent.
    try:
        tx = contract.constructor().build_transaction({
            "from": account.address,
            "chainId": w3.eth.chain_id,
            "nonce": w3.eth.get_transaction_count(account.address),
            "maxFeePerGas": 2 * base_fee + tip,
            "maxPriorityFeePerGas": tip,
        })
    except Exception as e:
        raise RuntimeError(f"Pre-flight check failed (nothing was sent, no ETH spent): {e}")
    tx["gas"] = int(tx["gas"] * 1.3)  # 30% safety margin (unused gas is not charged)

    max_cost = tx["gas"] * tx["maxFeePerGas"]
    balance = w3.eth.get_balance(account.address)
    print(f"Gas limit: {tx['gas']:,}. Worst-case cost: {w3.from_wei(max_cost, 'ether')} ETH "
          f"(wallet has {w3.from_wei(balance, 'ether')} ETH)")
    if max_cost > balance:
        raise RuntimeError("Not enough test ETH for this deployment. Get more from a faucet.")
    print("Signing and broadcasting...")
    signed = account.sign_transaction(tx)
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    tx_hash = w3.eth.send_raw_transaction(raw)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
    tx_hex = w3.to_hex(tx_hash)

    if receipt.status != 1:
        raise RuntimeError(f"Deployment FAILED on-chain (used {receipt.gasUsed:,} of {tx['gas']:,} gas). "
                           f"Open this on Etherscan to see why: {tx_hex}")

    address = receipt.contractAddress
    for _ in range(10):  # a node may be a block behind; give it a moment
        if len(w3.eth.get_code(address)) > 0:
            return address, tx_hex, receipt.gasUsed
        time.sleep(3)
    raise RuntimeError(f"Transaction succeeded but no contract code is visible at {address} yet. "
                       f"Wait a minute and run check_chain.py. Tx: {tx_hex}")


def save_address(address, env_path=None):
    env_path = env_path or os.path.join(ROOT, ".env")
    text = open(env_path).read() if os.path.exists(env_path) else ""
    line = f"CONTRACT_ADDRESS={address}"
    if re.search(r"^CONTRACT_ADDRESS=.*$", text, flags=re.M):
        text = re.sub(r"^CONTRACT_ADDRESS=.*$", lambda m: line, text, flags=re.M)
    else:
        text = text.rstrip("\n") + ("\n" if text else "") + line + "\n"
    with open(env_path, "w") as f:
        f.write(text)


def main():
    from config import Config
    w3 = Web3(Web3.HTTPProvider(Config.WEB3_PROVIDER_URI))
    if not w3.is_connected():
        raise ConnectionError("Cannot connect. Check WEB3_PROVIDER_URI in .env")
    if w3.eth.chain_id != 11155111:
        raise ValueError(f"Connected to chain {w3.eth.chain_id}, not Sepolia (11155111).")

    account = w3.eth.account.from_key(Config.PRIVATE_KEY)
    balance = w3.eth.get_balance(account.address)
    print(f"Wallet {account.address} balance: {w3.from_wei(balance, 'ether')} ETH")
    if balance == 0:
        raise ValueError("Wallet has 0 Sepolia ETH. Use a faucet first.")

    abi, bytecode = compile_contract()
    address, tx_hash, gas_used = deploy_contract(w3, Config.PRIVATE_KEY, abi, bytecode)

    save_address(address)
    print("\nSUCCESS: contract deployed and verified on-chain")
    print(f"  Contract address : {address}")
    print(f"  Gas used         : {gas_used:,}")
    print(f"  Transaction      : https://sepolia.etherscan.io/tx/{tx_hash}")
    print(f"  Contract page    : https://sepolia.etherscan.io/address/{address}")
    print("CONTRACT_ADDRESS was saved into .env. Restart the app so it picks it up.")


if __name__ == "__main__":
    main()
