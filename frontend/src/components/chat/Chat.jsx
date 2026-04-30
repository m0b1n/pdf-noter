import { useState, useRef, useEffect } from "react";
import { api } from "../../api/client";
import "./Chat.css";

const Chat = ({ documentId }) => {
  const [isOpen, setIsOpen] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    if (isOpen && inputRef.current) {
      inputRef.current.focus();
    }
  }, [isOpen]);

  const handleSend = async () => {
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();

    setInput("");
    setMessages((prev) => [
      ...prev,
      {
        role: "user",
        content: userMessage,
      },
    ]);
    setIsLoading(true);

    try {
      const result = await api.chat({
        sessionId,
        documentId,
        message: userMessage,
      });

      setSessionId(result.session_id);

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: result.answer,
          sources: result.sources || [],
        },
      ]);
    } catch (error) {
      console.error("Chat error:", error);

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            "Sorry, I encountered an error while processing your message. Error: " +
            error.message,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    async function loadExistingChat() {
      if (!documentId) return;

      try {
        const result = await api.getDocumentChat(documentId);

        if (result.session_id) {
          setSessionId(result.session_id);
          setMessages(result.messages || []);
        } else {
          setSessionId(null);
          setMessages([]);
        }
      } catch (error) {
        console.error("Failed to load existing chat:", error);
      }
    }

    loadExistingChat();
  }, [documentId]);

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <>
      <button
        className={`chat-button ${isOpen ? "chat-button-hidden" : ""}`}
        onClick={() => setIsOpen(true)}
        title="Ask questions about the PDF"
      >
        💬
      </button>

      {isOpen && (
        <div className="chat-container">
          <div className="chat-header">
            <h3 className="chat-title">PDF Assistant</h3>

            <button
              className="chat-close-button"
              onClick={() => setIsOpen(false)}
              aria-label="Close chat"
            >
              &times;
            </button>
          </div>

          <div className="chat-messages">
            {messages.length === 0 ? (
              <div className="chat-welcome">
                <p>Ask me anything.</p>
                <p className="chat-welcome-hint">
                  For now, this chat is connected to the local backend LLM. PDF retrieval will be added next.
                </p>
              </div>
            ) : (
              messages.map((msg, index) => (
                <div
                  key={index}
                  className={`chat-message chat-message-${msg.role}`}
                >
                  <div className="chat-message-content">{msg.content}</div>

                  {msg.sources?.length > 0 && (
                    <div className="chat-sources">
                      {msg.sources.slice(0, 3).map((source, i) => (
                        <span key={i} className="chat-source">
                          Page {source.page}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}

            {isLoading && (
              <div className="chat-message chat-message-assistant">
                <div className="chat-message-content">
                  <span className="chat-loading">Thinking...</span>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          <div className="chat-input-container">
            <textarea
              ref={inputRef}
              className="chat-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a question..."
              rows={2}
              disabled={isLoading}
            />

            <button
              className="chat-send-button"
              onClick={handleSend}
              disabled={!input.trim() || isLoading}
            >
              Send
            </button>
          </div>
        </div>
      )}
    </>
  );
};

export default Chat;