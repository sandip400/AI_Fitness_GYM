'use client'
import { useState, useEffect, useRef } from 'react'
import { sendMessage, getChatHistory } from '@/lib/api'
import useStore from '@/store/useStore'
import { Send, Bot, User, Heart, Frown, Meh } from 'lucide-react'

interface Message {
  role:      'user' | 'assistant'
  content:   string
  sentiment?: string
}

export default function ChatPage() {
  const { user } = useStore()
  const bottomRef = useRef<HTMLDivElement>(null)

  const [messages,    setMessages]    = useState<Message[]>([])
  const [input,       setInput]       = useState('')
  const [loading,     setLoading]     = useState(false)
  const [history,     setHistory]     = useState<any[]>([])
  const [motivMode,   setMotivMode]   = useState(false)

  useEffect(() => {
    getChatHistory(30).then(r => {
      const msgs: Message[] = r.data.map((m: any) => ({
        role: m.role, content: m.content, sentiment: m.sentiment,
      }))
      setMessages(msgs)
    }).catch(() => {
      // Start with welcome message if no history
      setMessages([{
        role: 'assistant',
        content: `Hey ${user?.full_name?.split(' ')[0] ?? 'there'}! 💪 I'm Flex, your AI gym buddy. Ask me anything about your workouts, nutrition, or motivation!`,
        sentiment: 'positive',
      }])
    })
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function send() {
    const text = input.trim()
    if (!text || loading) return
    setInput('')

    const userMsg: Message = { role: 'user', content: text }
    setMessages(prev => [...prev, userMsg])
    setLoading(true)

    try {
      // Build last 10 messages as conversation history for context
      const convHistory = messages.slice(-10).map(m => ({ role: m.role, content: m.content }))
      const res = await sendMessage({ message: text, conversation_history: convHistory })
      const data = res.data
      setMotivMode(data.motivational_mode)
      setMessages(prev => [...prev, {
        role: 'assistant', content: data.reply, sentiment: data.sentiment,
      }])
    } catch (e: any) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, I had trouble connecting. Make sure Ollama is running (`ollama serve`).',
        sentiment: 'neutral',
      }])
    }
    setLoading(false)
  }

  const QUICK = [
    "What should I eat post-workout?",
    "I feel like skipping today 😔",
    "Give me a 10-min home workout",
    "How much protein do I need?",
  ]

  const SentimentIcon = ({ s }: { s?: string }) => {
    if (s === 'positive') return <Heart size={10} className="text-pink-400"/>
    if (s === 'negative') return <Frown size={10} className="text-gray-400"/>
    return <Meh size={10} className="text-gray-300"/>
  }

  return (
    <div className="max-w-2xl mx-auto flex flex-col h-[calc(100vh-80px)]">
      {/* Header */}
      <div className={`flex items-center gap-3 px-1 py-3 border-b border-gray-200 ${motivMode ? 'bg-orange-50 -mx-1 px-3 rounded-t-xl' : ''}`}>
        <div className="bg-blue-600 text-white p-2 rounded-full"><Bot size={18}/></div>
        <div>
          <p className="font-semibold text-gray-800">Flex — AI Gym Buddy</p>
          <p className="text-xs text-gray-400">
            {motivMode ? '💪 Motivational mode activated' : 'Powered by Llama3 (runs locally)'}
          </p>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto py-4 space-y-3">
        {messages.map((msg, i) => (
          <div key={i} className={`flex gap-2 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
            {/* Avatar */}
            <div className={`flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-white text-xs ${
              msg.role === 'user' ? 'bg-blue-500' : 'bg-gray-700'
            }`}>
              {msg.role === 'user' ? <User size={14}/> : <Bot size={14}/>}
            </div>

            {/* Bubble */}
            <div className={`max-w-[75%] ${msg.role === 'user' ? 'items-end' : 'items-start'} flex flex-col gap-0.5`}>
              <div className={`rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-blue-600 text-white rounded-tr-sm'
                  : 'bg-white border border-gray-200 text-gray-800 rounded-tl-sm'
              }`}>
                {msg.content}
              </div>
              {msg.role === 'assistant' && (
                <div className="flex items-center gap-1 px-1">
                  <SentimentIcon s={msg.sentiment}/>
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex gap-2">
            <div className="w-7 h-7 rounded-full bg-gray-700 flex items-center justify-center text-white">
              <Bot size={14}/>
            </div>
            <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3">
              <div className="flex gap-1">
                {[0,1,2].map(i => (
                  <div key={i} className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce"
                    style={{ animationDelay: `${i * 0.15}s` }}/>
                ))}
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef}/>
      </div>

      {/* Quick prompts */}
      {messages.length <= 2 && (
        <div className="flex flex-wrap gap-2 mb-3">
          {QUICK.map(q => (
            <button key={q} onClick={() => { setInput(q) }}
              className="text-xs bg-gray-100 hover:bg-gray-200 text-gray-600 px-3 py-1.5 rounded-full transition-colors">
              {q}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="flex gap-2 pb-safe pt-2 border-t border-gray-100">
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && !e.shiftKey && send()}
          placeholder="Ask Flex anything..."
          className="flex-1 border border-gray-300 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        <button onClick={send} disabled={loading || !input.trim()}
          className="bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white px-4 py-2.5 rounded-xl transition-colors">
          <Send size={16}/>
        </button>
      </div>
    </div>
  )
}
