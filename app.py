"""TraceChain live demo UI.  Run:  streamlit run app.py"""
import os
import streamlit as st

from config import Config
from src.face.detector import FaceDetector
from src.face.matcher import FaceMatcher
from src.search.lens import LensSearch
from src.content.extractor import ContentExtractor
from src.content.canonicalizer import ContentCanonicalizer
from src.crypto.hashing import Hasher

st.set_page_config(page_title="TraceChain", page_icon="🔗", layout="wide")
ETHERSCAN = "https://sepolia.etherscan.io/tx/"


@st.cache_resource(show_spinner="Loading face model (first time takes a while)...")
def load_models():
    return FaceDetector(), FaceMatcher(threshold=0.5)


@st.cache_resource(show_spinner="Connecting to Sepolia...")
def load_chain():
    from src.blockchain.ethereum import BlockchainRegistry
    return BlockchainRegistry()


def get_chain():
    try:
        return load_chain()
    except Exception as e:
        st.error(f"Blockchain not available: {e}")
        return None


def run_trace(path: str, write_chain: bool):
    detector, matcher = load_models()
    lens = LensSearch()
    Config.validate_serpapi()

    with st.status("Running pipeline...", expanded=True) as status:
        st.write("**1/6** Reading the face in your photo")
        query = detector.process_image(path)

        st.write("**2/6** Searching Google Lens")
        candidates = lens.extract_candidates(lens.search(path), limit=5)
        st.write(f"Found {len(candidates)} visual matches")

        st.write("**3/6** Downloading candidate images")
        downloaded = lens.download_candidates(candidates)

        st.write("**4/6** Comparing faces")
        scored = matcher.match_candidates(query["embedding"], downloaded, detector)
        best = matcher.select_best_match(scored)
        status.update(label="Matching done", state="complete")

    st.subheader("Face matching results")
    if scored:
        cols = st.columns(len(scored))
        for col, c in zip(cols, scored):
            col.image(c["local_path"], width="stretch")
            col.metric(f"Candidate {c['index']}", f"{c['similarity']:.3f}",
                       "match" if c["is_match"] else "no match")
    if not best:
        st.error("No authentic match found online. Nothing was registered.")
        return

    meta = ContentExtractor.extract_metadata(best)
    sha = Hasher.hash_file(best["local_path"])
    phash = Hasher.perceptual_hash(best["local_path"])
    canonical = ContentCanonicalizer.canonicalize(meta, sha, phash, meta["image_source"])
    fingerprint = Hasher.hash_string(canonical)

    st.subheader("Fingerprint")
    st.write(f"**Title:** {meta['title']}")
    st.write(f"**Source:** {meta['url']}")
    st.write(f"**Image used:** {meta['image_source']}")
    with st.expander("Exact text that was hashed"):
        st.code(canonical, language="json")
    st.code(f"0x{fingerprint}", language="text")

    st.subheader("Blockchain")
    chain = get_chain()
    if chain is None:
        return
    if chain.verify_content(fingerprint):
        st.success("VERIFIED: this fingerprint is already on the blockchain.")
    elif not write_chain:
        st.info("New fingerprint. Writing to blockchain is switched off (dry run).")
    else:
        with st.spinner("Signing and sending transaction (about 15 seconds)..."):
            tx = chain.register_content(fingerprint, meta["url"])
        if tx:
            tx = tx if tx.startswith("0x") else "0x" + tx
            st.success("Registered on the blockchain.")
            st.markdown(f"[View transaction on Etherscan]({ETHERSCAN}{tx})")
            st.code(tx, language="text")


def verify_tab():
    st.write("Paste a fingerprint to check whether it is on the blockchain.")
    fp = st.text_input("Fingerprint (64 hex characters, with or without 0x)")
    if st.button("Check") and fp:
        fp = fp.strip().removeprefix("0x")
        chain = get_chain()
        if chain is None:
            return
        try:
            if not chain.verify_content(fp):
                st.warning("Not found. This fingerprint was never registered.")
                return
            url, ts, who, _ = chain.contract.functions.registry(bytes.fromhex(fp)).call()
            st.success("Found on the blockchain.")
            st.write(f"**Source URL:** {url}")
            st.write(f"**Registered at (unix time):** {ts}")
            st.write(f"**Registered by wallet:** {who}")
        except Exception as e:
            st.error(f"Could not check: {e}")


st.title("🔗 TraceChain")
st.caption("Find where a face photo appears online, then record a tamper-proof fingerprint on Ethereum (Sepolia test network).")

with st.sidebar:
    st.header("Setup check")
    st.write("SerpApi key:", "✅" if Config.SERPAPI_KEY and "paste_your" not in Config.SERPAPI_KEY else "❌")
    st.write("Alchemy URL:", "✅" if Config.WEB3_PROVIDER_URI else "❌")
    st.write("Wallet key:", "✅" if Config.PRIVATE_KEY else "❌")
    st.write("Contract:", "✅" if os.getenv("CONTRACT_ADDRESS") else "❌")
    write_chain = st.toggle("Write to blockchain", value=True,
                            help="Turn off for a dry run that only checks, without spending test ETH.")

trace_tab, verify_tab_ = st.tabs(["Trace an image", "Verify a fingerprint"])

with trace_tab:
    up = st.file_uploader("Upload a photo with a clear face", type=["jpg", "jpeg", "png", "webp"])
    if up:
        os.makedirs(os.path.join("data", "input"), exist_ok=True)
        path = os.path.join("data", "input", up.name)
        with open(path, "wb") as f:
            f.write(up.getbuffer())
        st.image(path, width=220, caption="Input")
        if st.button("Run TraceChain", type="primary"):
            try:
                run_trace(path, write_chain)
            except Exception as e:
                st.error(f"Pipeline error: {e}")

with verify_tab_:
    verify_tab()
