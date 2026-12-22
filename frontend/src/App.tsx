import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

type Restaurant = { id: string; name: string; city: string; cuisine: string; rating: number; is_open: number }
type CartItem = { dish_id: string; name: string; quantity: number; price: number; line_total: number }
type Cart = { items: CartItem[]; subtotal: number; delivery_fee: number; tax: number; total: number }
type Message = { role: 'user' | 'assistant' | 'tool'; text: string }

const API = import.meta.env.VITE_API_URL || ''

function App() {
  const [token, setToken] = useState(localStorage.getItem('twiggy_token') || '')
  const [email, setEmail] = useState('demo@twiggy.local')
  const [password, setPassword] = useState('demo123')
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [city, setCity] = useState('')
  const [cart, setCart] = useState<Cart | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [authError, setAuthError] = useState('')
  const [address, setAddress] = useState('Koramangala, Bengaluru')
  const chatEnd = useRef<HTMLDivElement>(null)

  const headers = (json = true): HeadersInit => ({
    ...(json ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  })

  async function api(path: string, options: RequestInit = {}) {
    const response = await fetch(`${API}${path}`, options)
    const body = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(body.detail || body.error || 'Request failed')
    return body
  }

  async function authenticate(register = false) {
    setAuthError('')
    try {
      const body = await api(register ? '/auth/register' : '/auth/login', {
        method: 'POST', headers: headers(), body: JSON.stringify({ email, password, name: 'Demo User' }),
      })
      localStorage.setItem('twiggy_token', body.access_token)
      setToken(body.access_token)
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Authentication failed')
    }
  }

  async function refreshCart(authToken = token) {
    if (!authToken) return
    const response = await fetch(`${API}/cart`, { headers: { Authorization: `Bearer ${authToken}` } })
    if (response.ok) setCart(await response.json())
  }

  useEffect(() => {
    api('/restaurants').then(setRestaurants).catch(() => setRestaurants([]))
  }, [])

  useEffect(() => {
    if (token) refreshCart(token)
  }, [token])

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function sendChat(event: FormEvent) {
    event.preventDefault()
    const text = input.trim()
    if (!text || loading) return
    setInput('')
    setMessages((old) => [...old, { role: 'user', text }])
    setLoading(true)
    try {
      const response = await fetch(`${API}/chat`, {
        method: 'POST', headers: headers(),
        body: JSON.stringify({ message: text }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail || 'Chat request failed')
      }
      const reader = response.body?.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let assistant = ''
      while (reader) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const chunks = buffer.split('\n\n')
        buffer = chunks.pop() || ''
        for (const chunk of chunks) {
          const line = chunk.split('\n').find((item) => item.startsWith('data:'))
          const eventName = chunk.split('\n').find((item) => item.startsWith('event:'))?.slice(6)
          if (!line) continue
          const data = JSON.parse(line.slice(5).trim())
          if (eventName === 'message') {
            assistant += data.content
            setMessages((old) => {
              const copy = [...old]
              const last = copy[copy.length - 1]
              if (last?.role === 'assistant') copy[copy.length - 1] = { role: 'assistant', text: assistant }
              else copy.push({ role: 'assistant', text: assistant })
              return copy
            })
          }
          if (eventName === 'tool') {
            setMessages((old) => [...old, { role: 'tool', text: `${data.name}: ${JSON.stringify(data.result).slice(0, 500)}` }])
            refreshCart(token)
          }
          if (eventName === 'error') throw new Error(data.error)
        }
      }
    } catch (error) {
      setMessages((old) => [...old, { role: 'assistant', text: `Error: ${error instanceof Error ? error.message : 'Chat unavailable'}` }])
    } finally {
      setLoading(false)
    }
  }

  async function confirmOrder() {
    setLoading(true)
    try {
      await api('/cart/address', { method: 'PUT', headers: headers(), body: JSON.stringify({ address, lat: 12.9716, lng: 77.5946 }) })
      const order = await api('/orders', { method: 'POST', headers: headers(), body: JSON.stringify({ confirmed: true, address, lat: 12.9716, lng: 77.5946 }) })
      setMessages((old) => [...old, { role: 'tool', text: `Order placed: ${order.order.id} - ${order.order.status}` }])
      refreshCart(token)
    } catch (error) {
      setMessages((old) => [...old, { role: 'assistant', text: `Error: ${error instanceof Error ? error.message : 'Could not place order'}` }])
    } finally {
      setLoading(false)
    }
  }

  if (!token) {
    return (
      <main className="auth">
        <section className="brand"><span>✦</span><h1>Twiggy Genie</h1><p>Tell us what you crave.</p></section>
        <section className="auth-card">
          <h2>Welcome</h2>
          <label>Email<input value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          {authError && <p className="error">{authError}</p>}
          <button onClick={() => authenticate(false)}>Sign in</button>
          <button className="secondary" onClick={() => authenticate(true)}>Create demo account</button>
        </section>
      </main>
    )
  }

  const visibleRestaurants = restaurants.filter((r) => !city || r.city === city)
  return (
    <main className="app">
      <header>
        <div className="logo">✦ <strong>Twiggy Genie</strong></div>
        <select value={city} onChange={(e) => setCity(e.target.value)}>
          <option value="">All cities</option>
          {['Bengaluru','Mumbai','Delhi','Hyderabad','Chennai','Pune'].map((name) => <option key={name}>{name}</option>)}
        </select>
        <button className="logout" onClick={() => { localStorage.removeItem('twiggy_token'); setToken('') }}>Sign out</button>
      </header>
      <section className="workspace">
        <aside className="restaurants">
          <h2>Restaurants</h2>
          {visibleRestaurants.slice(0, 12).map((r) => (
            <button className="restaurant" key={r.id} onClick={() => setInput(`Recommend safe dishes from ${r.name} ${r.id}`)}>
              <span><b>{r.name}</b><small>{r.city} · {r.cuisine}</small></span>
              <em>{r.rating} ★</em>
              {!r.is_open && <i>Closed</i>}
            </button>
          ))}
        </aside>
        <section className="chat">
          <div className="chat-head"><h2>Genie</h2><span>{loading ? 'Thinking…' : 'Ready'}</span></div>
          <div className="messages">
            {messages.length === 0 && <div className="empty">What would you like to eat today?</div>}
            {messages.map((message, index) => (
              <div className={`message ${message.role}`} key={index}>{message.text}</div>
            ))}
            <div ref={chatEnd} />
          </div>
          <form onSubmit={sendChat} className="composer">
            <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Find vegetarian dinner under ₹350…" disabled={loading} />
            <button disabled={loading || !input.trim()}>{loading ? '…' : 'Send'}</button>
          </form>
        </section>
        <aside className="cart">
          <h2>Your cart</h2>
          {!cart?.items.length ? <p className="empty-cart">Your cart is empty</p> : (
            <>
              {cart.items.map((item) => <div className="cart-item" key={item.dish_id}><span><b>{item.name}</b><small>₹{item.price} × {item.quantity}</small></span><strong>₹{item.line_total}</strong></div>)}
              <div className="totals"><p><span>Subtotal</span><b>₹{cart.subtotal}</b></p><p><span>Delivery</span><b>₹{cart.delivery_fee}</b></p><p><span>Tax</span><b>₹{cart.tax}</b></p><p className="total"><span>Total</span><b>₹{cart.total}</b></p></div>
              <label>Delivery address<input value={address} onChange={(e) => setAddress(e.target.value)} /></label>
              <button className="confirm" onClick={confirmOrder} disabled={loading}>Confirm & place order</button>
            </>
          )}
        </aside>
      </section>
    </main>
  )
}

export default App
