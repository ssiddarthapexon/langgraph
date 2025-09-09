// src/App.jsx

import React, { useState } from "react";
import DarkVeil from "./DarkVeil";
import DecryptedText from "./DecryptedText";
import ShinyText from "./ShinyText";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import styles from "./markdown-styles.module.css";

const API = "http://127.0.0.1:8000"; // change if needed

export default function App() {
  const [mode, setMode] = useState("auto"); // "auto" | "qa" | "career"
  const [query, setQuery] = useState("");
  const [background, setBackground] = useState("");
  const [feedback, setFeedback] = useState("");

  const [loading, setLoading] = useState(false);

  // QA results
  const [answer, setAnswer] = useState(null);
  const [agent, setAgent] = useState(null);

  // Career results
  const [preview, setPreview] = useState(null);
  const [roadmap, setRoadmap] = useState(null);
  const [stateBlob, setStateBlob] = useState(null);

  // Markdown rendering for output

  function resetOutputs() {
    setAnswer(null);
    setAgent(null);
    setPreview(null);
    setRoadmap(null);
    // keep feedback so you can tweak and re-run
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    resetOutputs();

    try {
      if (mode === "qa") {
        // --- QA path ---
        const r = await fetch(`${API}/qa/query`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query }),
        });
        const data = await r.json();
        setAnswer(data.answer || "No answer");
        setAgent(data.agent_used || "Unknown");
        setStateBlob(null);
      } else if (mode === "career") {
        // --- Career HITL path: first pass -> preview ---
        const r = await fetch(`${API}/career/preview`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target_role: query, background }),
        });
        const data = await r.json();
        setPreview(data.preview_md || "No preview");
        setStateBlob(data.state || null);
      } else {
        // --- Auto route ---
        const r = await fetch(`${API}/auto`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query, background }),
        });
        const data = await r.json();
        if (data.mode === "qa") {
          setAnswer(data.answer || "No answer");
          setAgent(data.agent_used || "Unknown");
          setStateBlob(null);
        } else {
          setPreview(data.preview_md || "No preview");
          setStateBlob(data.state || null);
        }
      }
    } catch (err) {
      console.error(err);
      setAnswer("Error: Could not connect to API");
      setAgent("Unknown");
    } finally {
      setLoading(false);
    }
  }

  async function handleRework() {
    if (!stateBlob) return;
    setLoading(true);
    try {
      const r = await fetch(`${API}/career/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          state: stateBlob,
          approved: false,
          feedback: feedback || "Please refresh trends and improve book resources.",
        }),
      });
      const data = await r.json();
      setPreview(data.preview_md || "No preview");
      setStateBlob(data.state || null);
      setRoadmap(null);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove() {
    if (!stateBlob) return;
    setLoading(true);
    try {
      const r = await fetch(`${API}/career/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          state: stateBlob,
          approved: true,
          feedback: feedback || "",
        }),
      });
      const data = await r.json();
      setRoadmap(data.roadmap_md || "No roadmap");
      setPreview(null);
      setStateBlob(data.state || null);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ minHeight: "100vh", position: "relative" }}>
      {/* Fixed background */}
      <div style={{ position: "fixed", inset: 0, zIndex: 0 }}>
        <DarkVeil
          speed={0.6}
          hueShift={8}
          noiseIntensity={0.03}
          scanlineIntensity={0.12}
          scanlineFrequency={2.5}
          warpAmount={0.05}
          resolutionScale={1}
        />
      </div>

      {/* Overlay UI */}
      <div
        style={{
          position: "relative",
          zIndex: 1,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          paddingTop: 80,
        }}
      >
        {/* Heading */}
        <div style={{ fontSize: 42, fontWeight: 800, marginBottom: 12 }}>
          <DecryptedText
            text="LangGraph Assistant"
            animateOn="view"
            sequential
            revealDirection="start"
            className=""
            encryptedClassName="opacity-60"
          />
        </div>

        {/* Subheading */}
        <div style={{ marginBottom: 24 }}>
          <ShinyText
            text="Auto routes to QA or Career. QA: Math/RAG/Search • Career: HITL preview → rework → approve."
            disabled={false}
            speed={3}
          />
        </div>

        {/* Mode selector */}
        <div style={{ display: "flex", gap: 16, marginBottom: 16 }}>
          {["auto", "qa", "career"].map((m) => (
            <label key={m} style={{ cursor: "pointer" }}>
              <input
                type="radio"
                name="mode"
                value={m}
                checked={mode === m}
                onChange={() => setMode(m)}
                style={{ marginRight: 6 }}
              />
              {m.toUpperCase()}
            </label>
          ))}
        </div>

        {/* Query form */}
        <form
          onSubmit={handleSubmit}
          style={{
            display: "flex",
            gap: 10,
            justifyContent: "center",
            flexWrap: "wrap",
            marginBottom: 10,
          }}
        >
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={mode === "career" ? "Target role (e.g., Data Analyst)" : "Ask me something…"}
            aria-label="Query"
            style={{
              padding: "12px 14px",
              width: 420,
              maxWidth: "92vw",
              borderRadius: 12,
              border: "1px solid #2d2d3a",
              outline: "none",
              background: "rgba(8,8,12,0.7)",
              color: "#e8e8ea",
              backdropFilter: "blur(4px)",
            }}
          />
          <button
            type="submit"
            disabled={loading || !query.trim()}
            style={{
              padding: "12px 18px",
              borderRadius: 12,
              border: "1px solid #2d2d3a",
              background: loading ? "#2b2b35" : "rgba(20,20,28,0.85)",
              color: "#fff",
              cursor: loading ? "default" : "pointer",
              backdropFilter: "blur(4px)",
            }}
          >
            {loading ? "Thinking…" : (mode === "career" ? "Preview Plan" : "Ask")}
          </button>
        </form>

        {/* Background input for Career mode */}
        {mode !== "qa" && (
          <textarea
            value={background}
            onChange={(e) => setBackground(e.target.value)}
            placeholder="Background (optional, Career mode uses it)"
            rows={2}
            style={{
              width: 420,
              maxWidth: "92vw",
              borderRadius: 12,
              border: "1px solid #2d2d3a",
              outline: "none",
              background: "rgba(8,8,12,0.7)",
              color: "#e8e8ea",
              padding: 12,
              backdropFilter: "blur(4px)",
              marginBottom: 10,
            }}
          />
        )}


        {/* QA result */}
        {answer && (
          <div
            style={{
              marginTop: 16,
              border: "1px solid #2d2d3a",
              borderRadius: 12,
              padding: 16,
              background: "rgba(15,15,20,0.85)",
              backdropFilter: "blur(8px)",
              textAlign: "left",
              maxWidth: 860,
            }}
          >
            <p style={{ fontSize: 12, color: "#aaa", marginBottom: 8 }}>
              Agent: <b>{agent}</b>
            </p>
            {typeof answer === 'string' && answer.trim() ? (
              <div className={styles.markdownContent}>
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{answer}</ReactMarkdown>
              </div>
            ) : (
              <div style={{ color: '#fff' }}>{answer ? String(answer) : 'No answer available.'}</div>
            )}
          </div>
        )}


        {/* Career preview */}
        {preview && (
          <div
            style={{
              marginTop: 16,
              border: "1px solid #2d2d3a",
              borderRadius: 12,
              padding: 16,
              background: "rgba(15,15,20,0.85)",
              backdropFilter: "blur(8px)",
              textAlign: "left",
              maxWidth: 860,
            }}
          >
            <p style={{ fontSize: 12, color: "#aaa", marginBottom: 8 }}>
              Career Preview
            </p>
            {typeof preview === 'string' && preview.trim() ? (
              <div className={styles.markdownContent}>
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{preview}</ReactMarkdown>
              </div>
            ) : (
              <div style={{ color: '#fff' }}>{preview ? String(preview) : 'No preview available.'}</div>
            )}

            {/* Feedback box + actions */}
            <div style={{ marginTop: 12, display: "flex", gap: 10, flexWrap: "wrap" }}>
              <textarea
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                placeholder="Optional feedback for rework (e.g., 'refresh trends and add more SQL resources')"
                rows={2}
                style={{
                  flex: 1,
                  minWidth: 280,
                  borderRadius: 12,
                  border: "1px solid #2d2d3a",
                  outline: "none",
                  background: "rgba(8,8,12,0.7)",
                  color: "#e8e8ea",
                  padding: 12,
                  backdropFilter: "blur(4px)",
                }}
              />
              <button
                onClick={handleRework}
                disabled={loading || !stateBlob}
                style={{
                  padding: "12px 18px",
                  borderRadius: 12,
                  border: "1px solid #2d2d3a",
                  background: loading ? "#2b2b35" : "rgba(20,20,28,0.85)",
                  color: "#fff",
                  cursor: loading ? "default" : "pointer",
                }}
              >
                {loading ? "Reworking…" : "Rework"}
              </button>
              <button
                onClick={handleApprove}
                disabled={loading || !stateBlob}
                style={{
                  padding: "12px 18px",
                  borderRadius: 12,
                  border: "1px solid #2d2d3a",
                  background: loading ? "#2b2b35" : "#1d6d3f",
                  color: "#fff",
                  cursor: loading ? "default" : "pointer",
                }}
              >
                {loading ? "Finalizing…" : "Approve"}
              </button>
            </div>
          </div>
        )}


        {/* Career roadmap */}
        {roadmap && (
          <div
            style={{
              marginTop: 16,
              border: "1px solid #2d2d3a",
              borderRadius: 12,
              padding: 16,
              background: "rgba(15,15,20,0.85)",
              backdropFilter: "blur(8px)",
              textAlign: "left",
              maxWidth: 860,
            }}
          >
            <p style={{ fontSize: 12, color: "#aaa", marginBottom: 8 }}>
              Final Roadmap
            </p>
            {typeof roadmap === 'string' && roadmap.trim() ? (
              <div className={styles.markdownContent}>
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{roadmap}</ReactMarkdown>
              </div>
            ) : (
              <div style={{ color: '#fff' }}>{roadmap ? String(roadmap) : 'No roadmap available.'}</div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
