import Alert from '@mui/material/Alert';
import { Component, type ReactNode } from 'react';

/** If the map cannot run (for example without WebGL), the routes and table still work. */
export class MapBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <Alert severity="warning" sx={{ m: 2 }}>
        The map could not be shown in this browser. Route results are still available.
      </Alert>
    );
  }
}
