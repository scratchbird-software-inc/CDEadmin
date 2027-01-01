import {act, render, screen, waitFor} from '@testing-library/react';
import {HostFigure} from 'sources/cdeadmin_ui/integrations/ddn/HostFigure';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/integrations/ddn/DDNViewerSurface', () => ({
  DDNViewerSurface: ({snapshot}) => <div data-testid="drawn">{snapshot.view}</div>,
}));

describe('a figure made by the host', () => {
  const Figure = withTheme(HostFigure);
  it('sends the data, shows the answer, and says when there is nothing to draw', async () => {
    const client = {makeFigure: jest.fn().mockResolvedValueOnce({workspace: {view: 'first'}}).mockResolvedValueOnce({workspace: null})};
    const {rerender} = render(<Figure client={client} name="map" data={{rows: [1]}} empty="Nothing here" />);
    expect(await screen.findByText('first')).toBeVisible();
    expect(client.makeFigure).toHaveBeenCalledWith('map', {rows: [1]});
    rerender(<Figure client={client} name="map" data={{rows: [1]}} empty="Nothing here" />);
    expect(client.makeFigure).toHaveBeenCalledTimes(1);
    rerender(<Figure client={client} name="map" data={{rows: []}} empty="Nothing here" />);
    expect(await screen.findByText('Nothing here')).toBeVisible();
  });
  it('asks once while a person types, and drops an answer that comes too late', async () => {
    let late;
    const client = {makeFigure: jest.fn().mockImplementationOnce(() => new Promise((done) => {late = done;})).mockResolvedValue({workspace: {view: 'newest'}})};
    const {rerender} = render(<Figure client={client} name="list" data={{filter: ''}} />);
    for(const filter of ['a', 'ab', 'abc']) rerender(<Figure client={client} name="list" data={{filter}} />);
    expect(await screen.findByText('newest')).toBeVisible();
    await act(async () => late({workspace: {view: 'old'}}));
    expect(screen.queryByText('old')).toBeNull();
    expect(client.makeFigure.mock.calls.map(([, data]) => data.filter)).toEqual(['', 'abc']);
  });
  it('shows an error instead of an old drawing', async () => {
    const client = {makeFigure: jest.fn().mockResolvedValueOnce({workspace: {view: 'first'}}).mockRejectedValueOnce(new Error('Refused'))};
    const {rerender} = render(<Figure client={client} name="a" data={{}} />);
    await screen.findByText('first');
    rerender(<Figure client={client} name="b" data={{}} />);
    await waitFor(() => expect(screen.getByText('Refused')).toBeVisible());
    expect(screen.queryByTestId('drawn')).toBeNull();
  });
});
