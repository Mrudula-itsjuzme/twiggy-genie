import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import './App.css'

type Restaurant = {
  id: string
  name: string
  city: string
  cuisine: string
  rating: number
  is_open: number
}

type Dish = {
  id: string
  restaurant_id: string
  name: string
  veg_type: string
  jain_friendly: boolean
  spice_level: number
  allergens: string[]
  price: number
  prep_minutes: number
  rating: number
  restaurant_name?: string
  city?: string
  is_open?: number
}

type CartItem = {
  dish_id: string
  name: string
  quantity: number
  price: number
  line_total: number
  restaurant_id: string
  veg_type: string
  jain_friendly: boolean
  allergens: string[]
  prep_minutes: number
}

type Cart = {
  items: CartItem[]
  subtotal: number
  delivery_fee: number
  tax: number
  total: number
  address: string | null
  lat: number | null
  lng: number | null
}

type Message = {
  role: 'user' | 'assistant' | 'tool'
  text: string
  tools?: { name: string; result: unknown }[]
  dishes?: Dish[]
}

type Profile = {
  id: number
  email: string
  name: string
  diet: string
  allergens: string[]
  city: string | null
  lat: number | null
  lng: number | null
}

type Order = {
  id: string
  status: string
  subtotal: number
  total: number
  address: string
  delivery_eta: number
  created_at: string
  restaurant_id: string
}

type CheckoutProposal = {
  proposal_id: string
  cart_version: number
  restaurant_id: string
  subtotal: number
  delivery_fee: number
  tax: number
  total: number
  address: string
  delivery_eta: number
  requires_high_value_confirm: boolean
  expires_at: string
  status: string
  simulated?: boolean
}

const API = import.meta.env.VITE_API_URL || ''

const starterPrompts = [
  'Something spicy under ₹250',
  'Surprise me with Jain food',
  'Quick dinner in 20 minutes',
  'Something comforting',
]

const photoByDish: { test: RegExp; url: string }[] = [
  { test: /biryani|rice/i, url: 'https://images.unsplash.com/photo-1563379926898-05f4575a45d8?auto=format&fit=crop&w=900&q=85' },
  { test: /dosa|idli|upma|vada/i, url: 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=900&q=85' },
  { test: /paneer|curry|masala/i, url: 'https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?auto=format&fit=crop&w=900&q=85' },
  { test: /chicken/i, url: 'https://images.unsplash.com/photo-1603495480647-6d5a31ae2ad7?auto=format&fit=crop&w=900&q=85' },
  { test: /prawn|fish|seafood/i, url: 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=900&q=85' },
  { test: /dessert|sweet|cake|ice cream/i, url: 'https://images.unsplash.com/photo-1551024506-0bccd828d307?auto=format&fit=crop&w=900&q=85' },
]

const fallbackPhoto = 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=900&q=85'

function dishPhoto(dish: Dish) {
  return photoByDish.find((item) => item.test.test(dish.name))?.url || fallbackPhoto
}

function classification(dish: Dish) {
  if (dish.jain_friendly) return 'Jain'
  if (dish.veg_type === 'veg') return 'Vegetarian'
  if (dish.veg_type === 'egg') return 'Egg'
  return 'Non-vegetarian'
}

function Icon({ name, size = 20 }: { name: 'search' | 'cart' | 'clock' | 'heart' | 'user' | 'moon' | 'sun' | 'close' | 'minus' | 'plus' | 'check' | 'bag' | 'home'; size?: number }) {
  const paths: Record<string, ReactNode> = {
    search: <><circle cx="11" cy="11" r="6" /><path d="m16 16 4 4" /></>,
    cart: <><path d="M3 5h2l2.2 9.2h9.7l2-6H6" /><circle cx="9" cy="19" r="1" /><circle cx="17" cy="19" r="1" /></>,
    clock: <><circle cx="12" cy="12" r="8" /><path d="M12 8v4l3 2" /></>,
    heart: <path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z" />,
    user: <><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>,
    moon: <path d="M20 15.5A8.5 8.5 0 0 1 8.5 4 8.5 8.5 0 1 0 20 15.5Z" />,
    sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M19 5l-1.5 1.5M6.5 17.5 5 19" /></>,
    close: <path d="m5 5 14 14M19 5 5 19" />,
    minus: <path d="M5 12h14" />,
    plus: <path d="M12 5v14M5 12h14" />,
    check: <path d="m5 12 4 4L19 6" />,
    bag: <><path d="M5 8h14l-1 13H6Z" /><path d="M9 9V6a3 3 0 0 1 6 0v3" /></>,
    home: <><path d="m3 11 9-8 9 8" /><path d="M5 10v10h14V10M9 20v-6h6v6" /></>,
  }
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>
}

function App() {
  const [token, setToken] = useState(localStorage.getItem('twiggy_token') || '')
  const [email, setEmail] = useState('demo@twiggy.local')
  const [password, setPassword] = useState('demo123')
  const [authError, setAuthError] = useState('')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [city, setCity] = useState('')
  const [restaurantQuery, setRestaurantQuery] = useState('')
  const [catalogue, setCatalogue] = useState<Dish[]>([])
  const [cart, setCart] = useState<Cart | null>(null)
  const [orders, setOrders] = useState<Order[]>([])
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [stage, setStage] = useState('')
  const [address, setAddress] = useState('Koramangala, Bengaluru')
  const [addressLocation, setAddressLocation] = useState<{ lat: number; lng: number } | null>(null)
  const [conversationId, setConversationId] = useState('')
  const [dark, setDark] = useState(localStorage.getItem('twiggy_theme') === 'dark')
  const [view, setView] = useState<'discover' | 'chat' | 'orders'>('discover')
  const [cartOpen, setCartOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [orderOpen, setOrderOpen] = useState<Order | null>(null)
  const [cartNotice, setCartNotice] = useState('')
  const [proposal, setProposal] = useState<CheckoutProposal | null>(null)
  const [highValueConfirmed, setHighValueConfirmed] = useState(false)
  const [checkoutBusy, setCheckoutBusy] = useState(false)
  const [checkoutError, setCheckoutError] = useState('')
  const [addingDishId, setAddingDishId] = useState<string | null>(null)
  const [addedDishId, setAddedDishId] = useState<string | null>(null)
  const [favorites, setFavorites] = useState<string[]>(JSON.parse(localStorage.getItem('twiggy_favorites') || '[]'))
  const chatEnd = useRef<HTMLDivElement>(null)
  const noticeTimer = useRef<number | null>(null)
  const addedTimer = useRef<number | null>(null)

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

  async function refreshProfile(authToken = token) {
    if (!authToken) return
    try {
      const data = await api('/profile', { headers: { Authorization: `Bearer ${authToken}` } })
      setProfile(data)
      if (data.city) setCity(data.city)
      if (data.lat && data.lng) setAddress(data.city || 'Current delivery location')
    } catch {
      setToken('')
      localStorage.removeItem('twiggy_token')
    }
  }

  async function refreshCart(authToken = token) {
    if (!authToken) return
    try {
      const data = await api('/cart', { headers: { Authorization: `Bearer ${authToken}` } })
      setCart(data)
      if (data.address) setAddress(data.address)
    } catch {
      setCart(null)
    }
  }

  async function refreshOrders(authToken = token) {
    if (!authToken) return
    try {
      setOrders(await api('/orders', { headers: { Authorization: `Bearer ${authToken}` } }))
    } catch {
      setOrders([])
    }
  }

  async function authenticate(register = false) {
    setAuthError('')
    try {
      const body = await api(register ? '/auth/register' : '/auth/login', {
        method: 'POST',
        headers: headers(),
        body: JSON.stringify({ email, password, name: 'Demo User' }),
      })
      localStorage.setItem('twiggy_token', body.access_token)
      setToken(body.access_token)
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Authentication failed')
    }
  }

  function showNotice(message: string, duration = 2400) {
    setCartNotice(message)
    if (noticeTimer.current) window.clearTimeout(noticeTimer.current)
    noticeTimer.current = window.setTimeout(() => setCartNotice(''), duration)
  }

  function clearProposal() {
    setProposal(null)
    setHighValueConfirmed(false)
    setCheckoutError('')
  }

  async function addToCart(dish: Dish) {
    if (addingDishId) return
    setAddingDishId(dish.id)
    try {
      const data = await api('/cart/items', {
        method: 'POST',
        headers: headers(),
        body: JSON.stringify({ dish_id: dish.id, quantity: 1 }),
      })
      setCart(data)
      clearProposal()
      setAddedDishId(dish.id)
      if (addedTimer.current) window.clearTimeout(addedTimer.current)
      addedTimer.current = window.setTimeout(() => setAddedDishId(null), 1600)
      showNotice(`${dish.name} added`)
    } catch (error) {
      showNotice(error instanceof Error ? error.message : 'Could not add item', 3400)
    } finally {
      setAddingDishId(null)
    }
  }

  async function updateQuantity(dishId: string, quantity: number) {
    try {
      if (quantity < 1) {
        setCart(await api(`/cart/items/${dishId}`, { method: 'DELETE', headers: headers() }))
      } else {
        setCart(await api(`/cart/items/${dishId}`, {
          method: 'PUT',
          headers: headers(),
          body: JSON.stringify({ quantity }),
        }))
      }
      clearProposal()
    } catch (error) {
      showNotice(error instanceof Error ? error.message : 'Could not update quantity', 3200)
    }
  }

  async function sendPrompt(prompt: string) {
    setView('chat')
    setInput(prompt)
    setTimeout(() => {
      const form = document.querySelector<HTMLFormElement>('.composer')
      form?.requestSubmit()
    }, 0)
  }

  async function sendChat(event: FormEvent) {
    event.preventDefault()
    const text = input.trim()
    if (!text || loading) return
    setInput('')
    setMessages((old) => [...old, { role: 'user', text }])
    setLoading(true)
    setStage('Sending request')
    try {
      const response = await fetch(`${API}/chat`, {
        method: 'POST',
        headers: headers(),
        body: JSON.stringify({ message: text, conversation_id: conversationId || undefined }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail || 'Chat request failed')
      }
      const reader = response.body?.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let assistant = ''
      let toolCalls: { name: string; result: unknown }[] = []
      let recommendationDishes: Dish[] = []
      while (reader) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const chunks = buffer.split('\n\n')
        buffer = chunks.pop() || ''
        for (const chunk of chunks) {
          const eventName = chunk.split('\n').find((line) => line.startsWith('event:'))?.slice(6)
          const dataLine = chunk.split('\n').find((line) => line.startsWith('data:'))
          if (!dataLine) continue
          const data = JSON.parse(dataLine.slice(5).trim())
          if (eventName === 'message') {
            assistant += data.content
            setMessages((old) => {
              const copy = [...old]
              const last = copy[copy.length - 1]
              if (last?.role === 'assistant') copy[copy.length - 1] = { role: 'assistant', text: assistant, dishes: recommendationDishes, tools: toolCalls }
              else copy.push({ role: 'assistant', text: assistant, dishes: recommendationDishes, tools: toolCalls })
              return copy
            })
          }
          if (eventName === 'tool') {
            toolCalls = [...toolCalls, { name: data.name, result: data.result }]
            setStage(data.name === 'search_dishes' ? 'Comparing catalogue matches' : `Using ${data.name}`)
            const result = data.result
            if (Array.isArray(result)) recommendationDishes = result.slice(0, 6).map(normalizeDish)
            else if (result?.dishes) recommendationDishes = result.dishes.slice(0, 6).map(normalizeDish)
            setMessages((old) => [...old, {
              role: 'tool',
              text: data.name,
              tools: [{ name: data.name, result: data.result }],
            }])
            refreshCart(token)
          }
          if (eventName === 'error') throw new Error(data.error)
          if (eventName === 'done' && data.conversation_id) setConversationId(data.conversation_id)
        }
      }
      setMessages((old) => {
        const copy = [...old]
        const lastAssistant = [...copy].reverse().findIndex((message) => message.role === 'assistant')
        if (lastAssistant >= 0) {
          const index = copy.length - 1 - lastAssistant
          copy[index] = { ...copy[index], dishes: recommendationDishes, tools: toolCalls }
        }
        return copy
      })
    } catch (error) {
      setMessages((old) => [...old, {
        role: 'assistant',
        text: `I couldn’t complete that request. ${error instanceof Error ? error.message : 'Please try again.'}`,
      }])
    } finally {
      setLoading(false)
      setStage('')
    }
  }

  function normalizeDish(dish: Record<string, unknown>): Dish {
    return {
      id: String(dish.id || dish.dish_id || ''),
      restaurant_id: String(dish.restaurant_id || ''),
      name: String(dish.name || 'Dish'),
      veg_type: String(dish.veg_type || 'veg'),
      jain_friendly: Boolean(dish.jain_friendly),
      spice_level: Number(dish.spice_level || 1),
      allergens: Array.isArray(dish.allergens) ? dish.allergens.map(String) : [],
      price: Number(dish.price || 0),
      prep_minutes: Number(dish.prep_minutes || 20),
      rating: Number(dish.rating || 4),
      restaurant_name: dish.restaurant_name ? String(dish.restaurant_name) : undefined,
      city: dish.city ? String(dish.city) : undefined,
      is_open: typeof dish.is_open === 'number' ? dish.is_open : undefined,
    }
  }

  async function reviewOrder() {
    if (!cart?.items.length || checkoutBusy) return
    setCheckoutBusy(true)
    setCheckoutError('')
    setHighValueConfirmed(false)
    setStage('Creating checkout review')
    try {
      const resolved = addressLocation || await api(
        `/delivery/geocode?address=${encodeURIComponent(address)}`,
      )
      setAddressLocation({ lat: resolved.lat, lng: resolved.lng })
      const updatedCart = await api('/cart/address', {
        method: 'PUT',
        headers: headers(),
        body: JSON.stringify({ address, lat: resolved.lat, lng: resolved.lng }),
      })
      setCart(updatedCart)
      const nextProposal: CheckoutProposal = await api('/checkout/proposal', {
        method: 'POST',
        headers: headers(),
      })
      setProposal(nextProposal)
    } catch (error) {
      setProposal(null)
      setCheckoutError(error instanceof Error ? error.message : 'Could not prepare checkout review.')
    } finally {
      setCheckoutBusy(false)
      setStage('')
    }
  }

  async function confirmProposal() {
    if (!proposal || checkoutBusy) return
    if (proposal.requires_high_value_confirm && !highValueConfirmed) {
      setCheckoutError('Please confirm the high-value order total above ₹2,000 before placing it.')
      return
    }
    setCheckoutBusy(true)
    setCheckoutError('')
    setStage('Confirming simulated order')
    try {
      const result = await api('/checkout/confirm', {
        method: 'POST',
        headers: headers(),
        body: JSON.stringify({
          proposal_id: proposal.proposal_id,
          confirmed: true,
          confirm_high_value: highValueConfirmed,
        }),
      })
      setProposal(null)
      setHighValueConfirmed(false)
      setMessages((old) => [...old, {
        role: 'assistant',
        text: `Order ${result.order.id} is confirmed. Your simulated status is ${result.order.status}.`,
      }])
      await refreshCart()
      await refreshOrders()
      setOrderOpen(result.order)
      setCartOpen(false)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'The order could not be confirmed.'
      setCheckoutError(message)
      if (/expired|changed|invalidated/i.test(message)) {
        setProposal(null)
        setHighValueConfirmed(false)
      }
    } finally {
      setCheckoutBusy(false)
      setStage('')
    }
  }

  async function cancelOrder(order: Order) {
    try {
      const result = await api(`/orders/${order.id}/cancel`, {
        method: 'POST',
        headers: headers(),
        body: JSON.stringify({}),
      })
      await refreshOrders()
      setOrderOpen(result.order)
    } catch (error) {
      setCartNotice(error instanceof Error ? error.message : 'Could not cancel order')
    }
  }

  async function reorder(order: Order) {
    try {
      const detail = await api(`/orders/${order.id}`, { headers: headers() })
      for (const item of detail.items) {
        await api('/cart/items', {
          method: 'POST',
          headers: headers(),
          body: JSON.stringify({ dish_id: item.dish_id, quantity: item.quantity }),
        })
      }
      await refreshCart()
      setCartOpen(true)
      setCartNotice('Previous order moved to your cart')
    } catch (error) {
      setCartNotice(error instanceof Error ? error.message : 'Could not reorder')
    }
  }

  function toggleFavorite(dishId: string) {
    const next = favorites.includes(dishId)
      ? favorites.filter((id) => id !== dishId)
      : [...favorites, dishId]
    setFavorites(next)
    localStorage.setItem('twiggy_favorites', JSON.stringify(next))
  }

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    localStorage.setItem('twiggy_theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    api('/restaurants').then(setRestaurants).catch(() => setRestaurants([]))
    api('/dishes/search', { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((dishes: Dish[]) => setCatalogue(dishes.slice(0, 8)))
      .catch(() => setCatalogue([]))
  }, [])

  useEffect(() => {
    if (!token) return
    refreshProfile(token)
    refreshCart(token)
    refreshOrders(token)
  }, [token])

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, view])

  useEffect(() => {
    return () => {
      if (noticeTimer.current) window.clearTimeout(noticeTimer.current)
      if (addedTimer.current) window.clearTimeout(addedTimer.current)
    }
  }, [])

  if (!token) {
    return (
      <main className="auth-shell">
        <section className="auth-story">
          <div className="auth-mark"><span>✦</span> Twiggy Genie</div>
          <div className="auth-copy">
            <p className="eyebrow">Your personal food concierge</p>
            <h1>Food that understands you.</h1>
            <p>Dietary needs, cravings, budget and timing — all considered before we recommend.</p>
          </div>
          <div className="auth-photo" role="img" aria-label="Indian meal presentation" />
        </section>
        <section className="auth-panel">
          <button className="theme-button" onClick={() => setDark(!dark)} aria-label={`Switch to ${dark ? 'light' : 'dark'} mode`}>
            <Icon name={dark ? 'sun' : 'moon'} />
          </button>
          <div className="auth-form">
            <p className="eyebrow">Welcome back</p>
            <h2>Good food, found thoughtfully.</h2>
            {authError && <div className="error-banner" role="alert">{authError}</div>}
            <label>Email<input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" /></label>
            <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" /></label>
            <button className="primary-button" onClick={() => authenticate(false)}>Sign in</button>
            <button className="text-button" onClick={() => authenticate(true)}>Create demo account</button>
          </div>
        </section>
      </main>
    )
  }

  const visibleRestaurants = restaurants.filter((restaurant) => {
    if (city && restaurant.city !== city) return false
    if (restaurantQuery) {
      const query = restaurantQuery.toLowerCase()
      return `${restaurant.name} ${restaurant.cuisine} ${restaurant.city}`.toLowerCase().includes(query)
    }
    return true
  })
  const greetingName = profile?.name?.split(' ')[0] || 'there'
  const activeCartItems = cart?.items || []

  return (
    <main className="product-shell">
      <header className="topbar">
        <button className="wordmark" onClick={() => setView('discover')} aria-label="Go to discovery"><span>✦</span> Twiggy Genie</button>
        <nav className="main-nav" aria-label="Primary navigation">
          <button className={view === 'discover' ? 'active' : ''} onClick={() => setView('discover')}>Discover</button>
          <button className={view === 'chat' ? 'active' : ''} onClick={() => setView('chat')}>Genie</button>
          <button className={view === 'orders' ? 'active' : ''} onClick={() => setView('orders')}>Orders</button>
        </nav>
        <div className="top-actions">
          <button className="icon-button" onClick={() => setDark(!dark)} aria-label={`Switch to ${dark ? 'light' : 'dark'} mode`}>
            <Icon name={dark ? 'sun' : 'moon'} />
          </button>
          <button className="profile-button" onClick={() => setProfileOpen(true)} aria-label="Open taste profile">
            <Icon name="user" /><span>{greetingName}</span>
          </button>
        </div>
      </header>

      {view === 'discover' && (
        <div className="discovery-layout">
          <aside className="discovery-restaurants">
            <div className="panel-heading">
              <p className="eyebrow">Explore nearby</p>
              <h2>Restaurants</h2>
            </div>
            <div className="discovery-search">
              <Icon name="search" size={16} />
              <input
                aria-label="Filter restaurants"
                placeholder="Search area or cuisine"
                value={restaurantQuery}
                onChange={(event) => setRestaurantQuery(event.target.value)}
              />
            </div>
            <div className="discovery-restaurant-list">
              {visibleRestaurants.slice(0, 10).map((restaurant) => (
                <button
                  className="discovery-restaurant"
                  key={restaurant.id}
                  onClick={() => sendPrompt(`Recommend dishes from ${restaurant.name} ${restaurant.id}`)}
                >
                  <span className="restaurant-monogram">{restaurant.name.charAt(0)}</span>
                  <span>
                    <b>{restaurant.name}</b>
                    <small>{restaurant.cuisine} · {restaurant.rating} ★ · {restaurant.is_open ? 'Open' : 'Closed'}</small>
                  </span>
                  <span aria-hidden="true">→</span>
                </button>
              ))}
            </div>
          </aside>
          <section className="discovery">
            <div className="greeting">
              <p className="eyebrow">{city || 'Bengaluru'} · Today</p>
              <h1>What sounds good, {greetingName}?</h1>
            </div>
            <button className="hero-search" onClick={() => setView('chat')}>
              <Icon name="search" size={22} />
              <span>Ask Genie anything about food</span>
              <kbd>Enter</kbd>
            </button>
            <div className="starter-row" aria-label="Conversation starters">
              {starterPrompts.map((prompt) => (
                <button key={prompt} onClick={() => sendPrompt(prompt)}>{prompt}</button>
              ))}
            </div>

            <div className="section-heading">
              <div><p className="eyebrow">Picked for you</p><h2>Worth staying for</h2></div>
              <button onClick={() => setView('chat')}>Ask for more <span aria-hidden="true">→</span></button>
            </div>
            <div className="dish-grid">
              {catalogue.map((dish) => (
                <article className="dish-card" key={dish.id}>
                  <div className="dish-photo" style={{ backgroundImage: `url("${dishPhoto(dish)}")` }}>
                    <button className={`favorite ${favorites.includes(dish.id) ? 'selected' : ''}`} onClick={() => toggleFavorite(dish.id)} aria-label={`${favorites.includes(dish.id) ? 'Remove' : 'Add'} ${dish.name} ${favorites.includes(dish.id) ? 'from' : 'to'} favorites`}>
                      <Icon name="heart" size={18} />
                    </button>
                    {dish.prep_minutes <= 20 && <span className="speed-tag"><Icon name="clock" size={14} /> ~{dish.prep_minutes} min</span>}
                  </div>
                  <div className="dish-content">
                    <div className="dish-title"><h3>{dish.name}</h3><strong>₹{dish.price}</strong></div>
                    <p>{dish.restaurant_name || visibleRestaurants.find((restaurant) => restaurant.id === dish.restaurant_id)?.name || 'Local restaurant'} · {dish.rating} ★</p>
                    <div className="dish-meta">
                      <span>{classification(dish)}</span>
                      {dish.allergens?.length ? <span>{dish.allergens.join(', ')}</span> : <span>No recorded allergens</span>}
                    </div>
                    <button
                      className={`add-button ${addedDishId === dish.id ? 'added' : ''}`}
                      onClick={() => addToCart(dish)}
                      disabled={addingDishId === dish.id}
                    >
                      <Icon name={addedDishId === dish.id ? 'check' : 'plus'} size={18} />
                      {addingDishId === dish.id ? 'Adding…' : addedDishId === dish.id ? 'Added' : 'Add'}
                    </button>
                  </div>
                </article>
              ))}
            </div>

            <div className="section-heading restaurants-heading">
              <div><p className="eyebrow">Near {city || 'you'}</p><h2>Restaurants in the mood</h2></div>
            </div>
            <div className="restaurant-row">
              {visibleRestaurants.slice(0, 6).map((restaurant) => (
                <button className="restaurant-card" key={restaurant.id} onClick={() => sendPrompt(`Recommend dishes from ${restaurant.name} ${restaurant.id}`)}>
                  <span className="restaurant-monogram">{restaurant.name.charAt(0)}</span>
                  <span><b>{restaurant.name}</b><small>{restaurant.cuisine} · {restaurant.rating} ★</small></span>
                  <span aria-hidden="true">→</span>
                </button>
              ))}
            </div>
          </section>
        </div>
      )}

      {view === 'chat' && (
        <section className="chat-layout">
          <aside className="chat-context">
            <p className="eyebrow">Your order context</p>
            <div className="context-block">
              <span>Diet</span><strong>{profile?.diet || 'Any'}</strong>
            </div>
            <div className="context-block">
              <span>Allergens</span><strong>{profile?.allergens?.length ? profile.allergens.join(', ') : 'None listed'}</strong>
            </div>
            <div className="context-block">
              <span>City</span><strong>{profile?.city || city || 'Not set'}</strong>
            </div>
            <button onClick={() => setProfileOpen(true)}>Edit taste profile</button>
          </aside>
          <div className="conversation">
            <div className="conversation-head">
              <div><p className="eyebrow">Twiggy Genie</p><h2>What shall we find?</h2></div>
              {loading && <div className="live-status" aria-live="polite"><span />{stage || 'Working'}</div>}
            </div>
            <div className="messages">
              {messages.length === 0 ? (
                <div className="chat-welcome">
                  <p className="eyebrow">Tonight feels like</p>
                  <h2>Let’s make a good choice.</h2>
                  <div className="starter-row">
                    {starterPrompts.map((prompt) => <button key={prompt} onClick={() => sendPrompt(prompt)}>{prompt}</button>)}
                  </div>
                </div>
              ) : messages.map((message, index) => (
                <div key={index}>
                  {message.role !== 'tool' && <div className={`message ${message.role}`}>{message.text}</div>}
                  {message.role === 'tool' && (
                    <details className="tool-details">
                      <summary><span /> MCP · {message.text}</summary>
                      <pre>{JSON.stringify(message.tools?.[0]?.result || {}, null, 2)}</pre>
                    </details>
                  )}
                  {message.dishes && message.dishes.length > 0 && (
                    <div className="response-dishes">
                      {message.dishes.map((dish) => (
                        <article className="response-dish" key={dish.id}>
                          <div className="response-photo" style={{ backgroundImage: `url("${dishPhoto(dish)}")` }} />
                          <div>
                            <h3>{dish.name}</h3>
                            <p>{classification(dish)} · ₹{dish.price} · ~{dish.prep_minutes} min prep</p>
                            {dish.allergens?.length ? <small>Recorded allergens: {dish.allergens.join(', ')}</small> : <small>No recorded allergens</small>}
                            <button onClick={() => addToCart(dish)} disabled={addingDishId === dish.id}>
                              {addingDishId === dish.id ? 'Adding…' : addedDishId === dish.id ? 'Added' : `Add · ₹${dish.price}`}
                            </button>
                          </div>
                        </article>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              <div ref={chatEnd} />
            </div>
            <form onSubmit={sendChat} className="composer">
              <input aria-label="Message Twiggy Genie" value={input} onChange={(event) => setInput(event.target.value)} placeholder="Tell Genie what you’re in the mood for…" disabled={loading} />
              <button type="submit" disabled={loading || !input.trim()} aria-label="Send message">{loading ? '···' : 'Send'}</button>
            </form>
          </div>
        </section>
      )}

      {view === 'orders' && (
        <section className="orders-page">
          <div className="section-heading"><div><p className="eyebrow">Past and current</p><h1>Your orders</h1></div></div>
          {orders.length === 0 ? (
            <div className="orders-empty"><Icon name="bag" size={28} /><h2>No orders yet</h2><p>Your first confirmed order will appear here.</p><button onClick={() => setView('discover')}>Discover food</button></div>
          ) : (
            <div className="order-list">
              {orders.map((order) => (
                <button className="order-row" key={order.id} onClick={() => setOrderOpen(order)}>
                  <span className="order-icon"><Icon name="bag" /></span>
                  <span>
                    <b>{order.id}</b>
                    <small className="order-meta">
                      <span className={`status-pill status-${order.status}`}>{order.status.replaceAll('_', ' ')}</span>
                      <span>{order.address}</span>
                    </small>
                  </span>
                  <span><strong>₹{order.total}</strong><small>View details →</small></span>
                </button>
              ))}
            </div>
          )}
        </section>
      )}

      <button className="mobile-cart-bar" onClick={() => setCartOpen(true)}>
        <span><Icon name="cart" /><b>{activeCartItems.reduce((sum, item) => sum + item.quantity, 0)} items</b></span>
        <strong>View cart · ₹{cart?.total || 0}</strong>
      </button>

      {cartNotice && <div className="toast" role="status">{cartNotice}</div>}

      <aside className={`cart-panel ${cartOpen ? 'open' : ''}`} aria-label="Cart">
        <div className="cart-head">
          <div><p className="eyebrow">Live cart</p><h2>Your order</h2></div>
          <button className="icon-button mobile-only" onClick={() => setCartOpen(false)} aria-label="Close cart"><Icon name="close" /></button>
        </div>
        {activeCartItems.length === 0 ? (
          <div className="empty-cart"><Icon name="bag" size={28} /><h3>Your cart is quiet</h3><p>Add something from discovery or ask Genie.</p></div>
        ) : (
          <>
            <div className="cart-items">
              {activeCartItems.map((item) => (
                <div className="cart-item" key={item.dish_id}>
                  <div><b>{item.name}</b><small>₹{item.price} each</small></div>
                  <div className="quantity-control">
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity - 1)} aria-label={`Reduce ${item.name}`}><Icon name="minus" size={16} /></button>
                    <span>{item.quantity}</span>
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity + 1)} aria-label={`Increase ${item.name}`}><Icon name="plus" size={16} /></button>
                  </div>
                  <strong>₹{item.line_total}</strong>
                </div>
              ))}
            </div>
            <label className="address-field">
              Delivery address
              <input
                value={address}
                onChange={(event) => {
                  setAddress(event.target.value)
                  setAddressLocation(null)
                  clearProposal()
                }}
                onBlur={async () => {
                  if (!address.trim()) return
                  try {
                    const resolved = await api(`/delivery/geocode?address=${encodeURIComponent(address)}`)
                    setAddressLocation({ lat: resolved.lat, lng: resolved.lng })
                  } catch {
                    setAddressLocation(null)
                  }
                }}
              />
            </label>
            {cart?.lat === null && <p className="constraint-note">A delivery address is required before checkout.</p>}
            {checkoutError && <div className="error-banner" role="alert">{checkoutError}</div>}
            <div className="cart-totals">
              <p><span>Subtotal</span><b>₹{cart?.subtotal || 0}</b></p>
              <p><span>Delivery</span><b>₹{cart?.delivery_fee || 0}</b></p>
              <p><span>Tax</span><b>₹{cart?.tax || 0}</b></p>
              <p className="grand-total"><span>Total</span><b>₹{cart?.total || 0}</b></p>
            </div>
            {!proposal ? (
              <>
                <button className="checkout-button" onClick={reviewOrder} disabled={checkoutBusy || !address.trim()}>
                  {checkoutBusy ? 'Preparing review…' : `Review order · ₹${cart?.total || 0}`}
                </button>
                <p className="confirmation-note">Creates a server-verified simulated quote. Nothing is placed yet.</p>
              </>
            ) : (
              <div className="proposal-card" role="region" aria-label="Checkout proposal review">
                <div className="proposal-head">
                  <strong>Review simulated quote</strong>
                  <span>{proposal.proposal_id}</span>
                </div>
                <p className="proposal-meta">
                  Total <b>₹{proposal.total}</b> · ETA ~{proposal.delivery_eta} min · v{proposal.cart_version}
                </p>
                {proposal.requires_high_value_confirm && (
                  <label className="proposal-warning">
                    <input
                      type="checkbox"
                      checked={highValueConfirmed}
                      onChange={(event) => setHighValueConfirmed(event.target.checked)}
                    />
                    <span>I explicitly confirm this high-value simulated order over ₹2,000 (₹{proposal.total}).</span>
                  </label>
                )}
                <button
                  className="checkout-button"
                  onClick={confirmProposal}
                  disabled={checkoutBusy || (proposal.requires_high_value_confirm && !highValueConfirmed)}
                >
                  {checkoutBusy ? 'Confirming…' : `Confirm simulated order · ₹${proposal.total}`}
                </button>
                <button className="text-button proposal-cancel" onClick={clearProposal} disabled={checkoutBusy}>
                  Edit cart instead
                </button>
              </div>
            )}
          </>
        )}
      </aside>
      {cartOpen && <button className="sheet-backdrop" onClick={() => setCartOpen(false)} aria-label="Close cart" />}

      {profileOpen && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setProfileOpen(false) }}>
          <section className="modal" role="dialog" aria-modal="true" aria-labelledby="profile-title">
            <div className="modal-head"><div><p className="eyebrow">Personal preferences</p><h2 id="profile-title">Taste profile</h2></div><button className="icon-button" onClick={() => setProfileOpen(false)} aria-label="Close taste profile"><Icon name="close" /></button></div>
            <TasteProfile profile={profile} onSaved={(next) => { setProfile(next); clearProposal(); setProfileOpen(false); showNotice('Taste profile saved') }} api={api} headers={headers} />
          </section>
        </div>
      )}

      {orderOpen && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setOrderOpen(null) }}>
          <section className="modal tracking-modal" role="dialog" aria-modal="true" aria-labelledby="tracking-title">
            <div className="modal-head"><div><p className="eyebrow">Simulated tracking</p><h2 id="tracking-title">{orderOpen.id}</h2></div><button className="icon-button" onClick={() => setOrderOpen(null)} aria-label="Close tracking"><Icon name="close" /></button></div>
            <div className="tracking-status">
              <div className="tracking-ring"><Icon name="bag" size={30} /></div>
              <div><p>{orderOpen.status.replaceAll('_', ' ')}</p><strong>Estimated arrival in {orderOpen.delivery_eta} min</strong></div>
            </div>
            <div className="timeline">
              {['confirmed', 'preparing', 'out_for_delivery', 'delivered'].map((step, index) => {
                const statusIndex = ['confirmed', 'preparing', 'out_for_delivery', 'delivered'].indexOf(orderOpen.status)
                const activeIndex = statusIndex >= 0 ? statusIndex : 0
                return <div className={index <= activeIndex ? 'active' : ''} key={step}><span><Icon name={index <= activeIndex ? 'check' : 'clock'} size={14} /></span><p>{step.replaceAll('_', ' ')}</p></div>
              })}
            </div>
            <p className="simulation-note">This is a simulated status timeline, not live GPS tracking.</p>
            <div className="tracking-actions">
              <button className="text-button" onClick={() => reorder(orderOpen)}>Reorder</button>
              {(orderOpen.status === 'confirmed' || orderOpen.status === 'preparing') && <button className="cancel-button" onClick={() => cancelOrder(orderOpen)}>Cancel order</button>}
            </div>
          </section>
        </div>
      )}
    </main>
  )
}

function TasteProfile({
  profile,
  onSaved,
  api,
  headers,
}: {
  profile: Profile | null
  onSaved: (profile: Profile) => void
  api: (path: string, options?: RequestInit) => Promise<any>
  headers: (json?: boolean) => HeadersInit
}) {
  const [diet, setDiet] = useState(profile?.diet || 'none')
  const [allergens, setAllergens] = useState<string[]>(profile?.allergens || [])
  const [city, setCity] = useState(profile?.city || 'Bengaluru')
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')

  async function save() {
    setSaving(true)
    setSaveError('')
    try {
      const updated = await api('/profile', {
        method: 'PUT',
        headers: headers(),
        body: JSON.stringify({ diet, allergens, city }),
      })
      onSaved(updated || { ...(profile as Profile), diet, allergens, city })
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : 'Could not save taste profile')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="profile-form">
      {saveError && <div className="error-banner" role="alert">{saveError}</div>}
      <fieldset>
        <legend>Diet preference</legend>
        <div className="choice-row">
          {['none', 'veg', 'jain', 'nonveg'].map((choice) => (
            <button className={diet === choice ? 'selected' : ''} type="button" key={choice} onClick={() => setDiet(choice)}>{choice === 'none' ? 'No preference' : choice === 'jain' ? 'Jain' : choice === 'veg' ? 'Vegetarian' : 'Non-vegetarian'}</button>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend>Allergen exclusions</legend>
        <div className="choice-row">
          {['peanut', 'dairy', 'gluten', 'soy', 'egg', 'shellfish', 'tree_nut'].map((allergen) => (
            <button className={allergens.includes(allergen) ? 'selected' : ''} type="button" key={allergen} onClick={() => setAllergens(allergens.includes(allergen) ? allergens.filter((item) => item !== allergen) : [...allergens, allergen])}>{allergen.replace('_', ' ')}</button>
          ))}
        </div>
      </fieldset>
      <p className="profile-note">Recorded allergen exclusions are enforced in search and checkout. Dishes with missing allergen data are blocked; this is not a medical safety guarantee.</p>
      <label>City<select value={city} onChange={(event) => setCity(event.target.value)}>{['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'].map((item) => <option key={item}>{item}</option>)}</select></label>
      <button className="primary-button" onClick={save} disabled={saving}>{saving ? 'Saving…' : 'Save taste profile'}</button>
    </div>
  )
}

export default App
