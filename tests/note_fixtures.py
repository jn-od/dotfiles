"""Synthetic machine notes for isolated Git/schema tests."""


def note_text(**overrides):
    fields = {'Date': '2026-11-24', 'Origin': 'test fixture', 'Kind': 'source',
              'Affected': 'test receivers', 'Risk': 'review-required', 'Activation': 'on-pull'}
    fields.update(overrides)
    sections = ['Changes', 'Machine status', 'Other-machine review', 'Centralization review',
                'Validation', 'Receiving steps', 'Rollback']
    return ('# Test change\n\n' + '\n'.join(f'- {key}: {value}' for key, value in fields.items())
            + '\n\n' + '\n\n'.join(f'## {title}\n\nReview receiver BEFORE pulling. Test fixture only.'
                                      for title in sections) + '\n')
