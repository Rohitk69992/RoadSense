import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { Provider } from './app/state'
import { Access } from './app/Access'
import App from './app/App'
import './styles/theme.css'
import './styles/app.css'
import './styles/workspace.css'
createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <Access>
      <Provider>
        <App />
      </Provider>
    </Access>
  </BrowserRouter>,
)
