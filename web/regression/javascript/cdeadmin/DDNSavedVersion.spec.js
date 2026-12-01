import {savedVersionOf} from 'sources/cdeadmin_ui/integrations/ddn/sharedDesignLibrary';

describe('savedVersionOf', () => {
  it('reads the version of a direct save result', () => {
    expect(savedVersionOf({design: {version: {version: 3}}})).toBe(3);
  });

  it('reads the version of a BI save, which nests the design under "saved"', () => {
    expect(
      savedVersionOf({saved: {design: {version: {version: 2}}}, question: {}})
    ).toBe(2);
  });

  it('falls back to the head version, and to null when nothing is reported', () => {
    expect(savedVersionOf({head_version: 5})).toBe(5);
    expect(savedVersionOf({})).toBeNull();
    expect(savedVersionOf(undefined)).toBeNull();
  });
});
