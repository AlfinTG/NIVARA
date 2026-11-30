import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import App from '../App';

describe('App placeholder', () => {
  it('renders Nivara heading and synthetic demo data banner', () => {
    render(<App />);

    const heading = screen.getByRole('heading', { level: 1, name: 'Nivara' });
    expect(heading).toBeInTheDocument();

    const banner = screen.getByText('Demo data is synthetic');
    expect(banner).toBeInTheDocument();
  });
});
