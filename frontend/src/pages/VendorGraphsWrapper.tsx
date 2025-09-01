import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'

export default function VendorGraphsWrapper() {
  const navigate = useNavigate()
  useEffect(() => {
    navigate('/vendor-graphs/view', { replace: true, state: { obj: { id: 1, name: 'DEMO Corp', symbol: 'DEMO' } } })
  }, [navigate])
  return null
}

