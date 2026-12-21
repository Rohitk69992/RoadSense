import { Link } from 'react-router-dom'
import mark from '../mark.svg'
export function Brand() {
  return (
    <Link className="brand" to="/" aria-label="RoadSense home">
      <span style={{ maskImage: 'url("' + mark + '")' }} aria-hidden="true" />
      RoadSense
    </Link>
  )
}
