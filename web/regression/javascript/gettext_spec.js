//////////////////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////////////////

import gettext from 'sources/gettext';
import translations from 'translations';

describe('translate', function () {
  describe('when there is no translation', function () {
    it('returns the original string', function () {
      expect(gettext('something else to be translated')).toEqual('something' +
        ' else to be translated');
    });

    describe('when there are substitutions', function () {
      it('interpolates a substitution', function () {
        expect(gettext('translate text for %s', 'Sarah')).toEqual('translate text for Sarah');
      });

      it('interpolates multiple substitutions', function () {
        expect(
          gettext('translate \'%s\' for %s', 'constitution', 'Sarah')
        ).toEqual('translate \'constitution\' for Sarah');
      });
    });

  });

  describe('when there is a translation', function () {
    beforeEach(function () {
      translations['something to be translated'] = 'etwas zum uebersetzen';
      translations['another translation for %s'] = 'eine weitere Uebersetzung fuer %s';
    });

    it('returns the translation', function () {
      expect(gettext('something to be translated')).toEqual('etwas zum uebersetzen');
    });

    describe('when there is a substitution', function () {
      it('interpolates the substitution', function () {
        expect(gettext('another translation for %s', 'Sarah'))
          .toEqual('eine weitere Uebersetzung fuer Sarah');
      });
    });
  });
});

describe('retranslate', function () {
  // Swedish translates "Ready" as "Redo", and Indonesian translates "State" as "Status": a translation that is also an
  // English source string must not be mapped back, or the English UI would show "Ready" for Redo and "State" for Status.
  it('leaves English source strings alone even when another language uses the same word', function () {
    expect(gettext.retranslate('Redo')).toBe('Redo');
    expect(gettext.retranslate('Status')).toBe('Status');
    expect(gettext.retranslate('Ready')).toBe('Ready');
  });

  it('still maps a translated string back to its source string', function () {
    expect(gettext.retranslate('Rétablir')).toBe('Redo');   // French (a word no other language shares with an English string)
  });
});

