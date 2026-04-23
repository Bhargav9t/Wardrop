import { useState, useEffect, useRef } from 'react'
import fernet from 'fernet'

function App() {
  const [history, setHistory] = useState([])
  const [localInput, setLocalInput] = useState('')
  const [isConnected, setIsConnected] = useState(false)
  const [aiEnabled, setAiEnabled] = useState(false)
  const [aiInsight, setAiInsight] = useState(null)
  
  const wsRef = useRef(null)

  const SERVER_HTTP_URL = `http://${window.location.hostname}:8000`
  const SERVER_WS_URL = `ws://${window.location.hostname}:8000/ws`
  
  const key = import.meta.env.VITE_FERNET_KEY;
  let secret = null;
  if (key) {
    secret = new fernet.Secret(key);
  }

  const encryptData = (text) => {
    if (!secret) return text;
    try {
      let token = new fernet.Token({ secret: secret });
      return token.encode(text);
    } catch (e) {
      console.error("Encryption failed", e);
      return text;
    }
  }

  const decryptData = (encryptedText) => {
    if (!secret || !encryptedText) return encryptedText;
    try {
      let token = new fernet.Token({
        secret: secret,
        token: encryptedText,
        ttl: 0
      });
      return token.decode();
    } catch (e) {
      return "Error: Could not decrypt payload. Check keys.";
    }
  }

  useEffect(() => {
    const connectWs = () => {
      const ws = new WebSocket(SERVER_WS_URL);
      
      ws.onopen = () => {
        setIsConnected(true);
      };
      
      ws.onmessage = (event) => {
        const decrypted = decryptData(event.data);
        setHistory(prev => {
          if (prev.length > 0 && prev[0].text === decrypted) return prev;
          return [{ id: Date.now(), text: decrypted }, ...prev].slice(0, 50);
        });
      };
      
      ws.onclose = () => {
        setIsConnected(false);
        setTimeout(connectWs, 3000);
      };
      
      ws.onerror = () => {
        ws.close();
      };

      wsRef.current = ws;
    };

    connectWs();

    return () => {
      if (wsRef.current) wsRef.current.close();
    }
  }, []);

  useEffect(() => {
    if (aiEnabled && history.length > 0) {
      const latestText = history[0].text;
      analyzeClipboard(latestText);
    } else {
      setAiInsight(null);
    }
  }, [aiEnabled, history]);

  const analyzeClipboard = async (text) => {
    try {
      const response = await fetch(`${SERVER_HTTP_URL}/analyze-clipboard`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: text })
      });
      if (response.ok) {
        const data = await response.json();
        setAiInsight(data.analysis.summary);
      }
    } catch (err) {
      console.error("AI Analysis failed", err);
    }
  };

  const handleCopy = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch (err) {
      alert('Failed to copy: ' + err);
    }
  }

  const sendToWebSocket = (text) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      const encrypted = encryptData(text);
      wsRef.current.send(encrypted);
      setLocalInput('');
    } else {
      alert('WebSocket not connected!');
    }
  }

  const handleSend = () => {
    if (!localInput.trim()) return;
    sendToWebSocket(localInput);
  }

  const handlePasteEvent = (e) => {
    const pastedText = e.clipboardData.getData('Text');
    if (!pastedText) return;
    sendToWebSocket(pastedText);
  }

  return (
    <div className="w-full max-w-5xl mx-auto flex flex-col items-center p-4 md:p-8 space-y-8">
      
      {/* Header */}
      <div className="flex flex-col items-center space-y-2 w-full mb-2">
        <h1 className="text-4xl md:text-5xl font-bold tracking-wider text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-indigo-500 mb-2">WardropBridge</h1>
        <div className="flex items-center space-x-2 bg-gray-900 px-4 py-1.5 rounded-full border border-gray-800 shadow-sm">
          <div className={`w-2.5 h-2.5 rounded-full shadow-[0_0_8px_rgba(0,0,0,0.5)] ${isConnected ? 'bg-green-500 shadow-green-500/50' : 'bg-red-500 shadow-red-500/50'}`}></div>
          <span className="text-sm font-medium text-gray-300">
            {isConnected ? 'Secure Local Link' : 'Disconnected'}
          </span>
        </div>
        {!secret && (
          <span className="text-xs text-red-400 font-bold mt-2">WARNING: No Encryption Key found in .env!</span>
        )}
      </div>

      {/* Main Grid Layout */}
      <div className="w-full grid grid-cols-1 md:grid-cols-2 gap-6 lg:gap-8 items-start">
        
        {/* Left Column: Live Feed */}
        <div className="w-full flex flex-col h-full">
          {/* Live Feed */}
          <div className="w-full bg-gray-900/50 backdrop-blur-sm border border-gray-800 rounded-2xl p-5 shadow-xl transition-all duration-300 flex flex-col h-[400px] md:h-[500px]">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4 flex items-center flex-shrink-0">
              <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 10h16M4 14h16M4 18h16"></path></svg>
              Live Feed
            </h2>
            
            <div className="flex-1 overflow-y-auto pr-2 space-y-4 scrollbar-thin scrollbar-thumb-gray-800 scrollbar-track-transparent">
              {history.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-gray-600 italic space-y-3">
                  <svg className="w-8 h-8 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"></path></svg>
                  <span>Waiting for incoming data...</span>
                </div>
              ) : (
                history.map((item, idx) => (
                  <div key={item.id} className="group relative bg-gray-950 border border-gray-800 rounded-xl p-4 hover:border-gray-700 transition-colors shadow-sm">
                    <p className="text-gray-200 text-sm whitespace-pre-wrap break-words leading-relaxed">{item.text}</p>
                    <button 
                      onClick={() => handleCopy(item.text)}
                      className="absolute top-2 right-2 p-1.5 bg-gray-800 rounded-md text-gray-400 opacity-0 group-hover:opacity-100 hover:text-white hover:bg-gray-700 transition-all shadow-sm"
                      title="Copy to clipboard"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3"></path></svg>
                    </button>
                    {idx === 0 && <span className="absolute -top-2.5 -left-2.5 bg-indigo-600 text-white text-[10px] font-bold px-2 py-0.5 rounded-full shadow-lg border border-indigo-500">LATEST</span>}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Column: Controls */}
        <div className="w-full flex flex-col space-y-6">
          
          {/* To Laptop Card */}
          <div className="w-full bg-gray-900/50 backdrop-blur-sm border border-gray-800 rounded-2xl p-6 shadow-xl transition-all duration-300 hover:border-gray-700">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4 flex items-center">
              <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 10l7-7m0 0l7 7m-7-7v18"></path></svg>
              Send to Laptop
            </h2>
            <textarea 
              value={localInput}
              onChange={(e) => setLocalInput(e.target.value)}
              onPaste={handlePasteEvent}
              placeholder="Type or paste text here..."
              className="w-full bg-gray-950 border border-gray-800 rounded-xl p-4 min-h-[140px] mb-4 text-gray-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none leading-relaxed shadow-inner"
            ></textarea>
            <button 
              onClick={handleSend}
              disabled={!localInput.trim()}
              className="w-full bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:from-gray-800 disabled:to-gray-800 disabled:text-gray-500 text-white font-medium py-3 px-4 rounded-xl transition-all duration-200 flex items-center justify-center space-x-2 shadow-lg disabled:shadow-none"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"></path></svg>
              <span>Encrypt & Beam</span>
            </button>
          </div>

          {/* AI Toggle */}
          <div className="w-full flex items-center justify-between bg-gray-900/50 backdrop-blur-sm border border-gray-800 rounded-2xl p-5 shadow-xl">
            <div className="pr-4">
              <h3 className="text-gray-200 font-semibold mb-1">AI Clipboard Analysis</h3>
              <p className="text-xs text-gray-500 leading-relaxed">Automatically analyze text as it arrives in the Live Feed.</p>
            </div>
            <button 
              onClick={() => setAiEnabled(!aiEnabled)}
              className={`relative inline-flex h-7 w-12 flex-shrink-0 items-center rounded-full transition-colors duration-300 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 focus:ring-offset-gray-900 ${aiEnabled ? 'bg-indigo-500' : 'bg-gray-700'}`}
            >
              <span className={`inline-block h-5 w-5 transform rounded-full bg-white transition-transform duration-300 shadow-sm ${aiEnabled ? 'translate-x-6' : 'translate-x-1'}`} />
            </button>
          </div>

          {/* AI Insight Card */}
          {aiEnabled && aiInsight && (
            <div className="w-full bg-indigo-900/20 border border-indigo-500/30 rounded-2xl p-5 shadow-inner animate-in fade-in slide-in-from-top-4 duration-300">
              <div className="flex items-start space-x-3">
                <div className="p-2 bg-indigo-500/20 rounded-lg flex-shrink-0">
                  <svg className="w-5 h-5 text-indigo-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path></svg>
                </div>
                <div>
                  <h4 className="text-xs font-bold text-indigo-300 uppercase tracking-wider mb-1.5">AI Insight</h4>
                  <p className="text-sm text-indigo-100/90 leading-relaxed">{aiInsight}</p>
                </div>
              </div>
            </div>
          )}
          
        </div>
      </div>
    </div>
  )
}

export default App
