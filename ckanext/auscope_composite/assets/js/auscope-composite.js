this.ckan.module('auscope-composite', function ($) {
  'use strict';

  return {
    options: {
      fieldName: '',
      fieldLabel: 'item',
      required: 'false'
    },

    initialize: function () {
      $.proxyAll(this, /_on/);
      this.fieldName = this.options.fieldName;
      this.fieldLabel = this.options.fieldLabel || 'item';
      this.isRequired = String(this.options.required) === 'true';
      this.template = this.el.find('template[data-composite-template]').html();

      this.el.on('click.auscopeComposite', '[data-composite-add]', this._onAdd);
      this.el.on(
        'click.auscopeComposite',
        '[data-composite-remove]',
        this._onRemove
      );
      this.el.on(
        'click.auscopeComposite',
        '[data-composite-toggle]',
        this._onToggle
      );
      this.el.on(
        'change.auscopeComposite input.auscopeComposite',
        '[data-composite-row] :input',
        this._onInput
      );
      this.el[0].addEventListener('invalid', this._onInvalid, true);

      this._reindexRows();
      this.el.find('[data-composite-row]').each(
        $.proxy(function (_index, element) {
          this._updateConditionals($(element));
        }, this)
      );
      this._updateRemoveButtons();
    },

    teardown: function () {
      this.el.off('.auscopeComposite');
      this.el[0].removeEventListener('invalid', this._onInvalid, true);
    },

    _rows: function () {
      return this.el.find('[data-composite-rows] > [data-composite-row]');
    },

    _onAdd: function (event) {
      event.preventDefault();
      if (!this.template) return;

      var index = this._rows().length + 1;
      var html = this.template.replace(/__index__/g, String(index));
      var row = $(html).first();
      this.el.find('[data-composite-rows]').append(row);
      this._reindexRows();
      this._updateConditionals(row);
      this._initializeModules(row);
      this._updateRemoveButtons();

      var focusTarget = row
        .find(
          ':input:visible:not([type="hidden"]):not([type="button"]):not([disabled])'
        )
        .first();
      if (focusTarget.length) focusTarget.trigger('focus');

      this._emit('row-added', row);
    },

    _onRemove: function (event) {
      event.preventDefault();
      var row = $(event.currentTarget).closest('[data-composite-row]');
      var rows = this._rows();

      if (this.isRequired && rows.length === 1) {
        this._clearRow(row);
        return;
      }

      var previous = row.prev('[data-composite-row]');
      var next = row.next('[data-composite-row]');
      row.detach();
      this._reindexRows();
      this._updateRemoveButtons();

      var focusTarget = previous.length ? previous : next;
      if (focusTarget.length) {
        focusTarget.find('[data-composite-toggle], :input').first().trigger('focus');
      } else {
        this.el.find('[data-composite-add]').trigger('focus');
      }
      this._emit('row-removed', row);
      row.remove();
    },

    _onToggle: function (event) {
      event.preventDefault();
      var button = $(event.currentTarget);
      var row = button.closest('[data-composite-row]');
      var content = row.find('[data-composite-content]').first();
      var expanded = button.attr('aria-expanded') === 'true';
      button.attr('aria-expanded', String(!expanded));
      content.prop('hidden', expanded);
    },

    _onInvalid: function (event) {
      var row = $(event.target).closest('[data-composite-row]');
      row.find('[data-composite-toggle]').first().attr('aria-expanded', 'true');
      row.find('[data-composite-content]').first().prop('hidden', false);
    },

    _onInput: function (event) {
      var row = $(event.target).closest('[data-composite-row]');
      this._updateConditionals(row);
      if (row.find('[data-composite-title-field]').length) this._updateRowTitle(row);
    },

    _clearRow: function (row) {
      row.find(':input').each(function () {
        var input = $(this);
        var type = (input.attr('type') || '').toLowerCase();
        if (type === 'checkbox' || type === 'radio') {
          input.prop('checked', false);
        } else if (input.is('select')) {
          input.prop('selectedIndex', 0);
        } else if (type !== 'button') {
          input.val('');
        }
      });
      this._updateConditionals(row);
      row.find(':input:visible:not([type="hidden"])').first().trigger('focus');
      this._emit('row-cleared', row);
    },

    _replaceIndex: function (value, oldIndex, newIndex) {
      if (!value) return value;
      var fieldToken = this.fieldName + '-' + oldIndex + '-';
      var nextFieldToken = this.fieldName + '-' + newIndex + '-';
      var rowToken = 'auscope-composite-' + this.fieldName + '-' + oldIndex;
      var nextRowToken = 'auscope-composite-' + this.fieldName + '-' + newIndex;
      return String(value)
        .split(fieldToken).join(nextFieldToken)
        .split(rowToken).join(nextRowToken);
    },

    _reindexRows: function () {
      var self = this;
      this._rows().each(function (position) {
        var row = $(this);
        var oldIndex = String(row.attr('data-row-index'));
        var newIndex = String(position + 1);

        row.find('[name], [id], [for], [aria-controls], [aria-labelledby], [aria-describedby]')
          .addBack('[id]')
          .each(function () {
            var element = $(this);
            ['name', 'id', 'for', 'aria-controls', 'aria-labelledby', 'aria-describedby'].forEach(
              function (attribute) {
                if (element.attr(attribute)) {
                  element.attr(
                    attribute,
                    self._replaceIndex(
                      element.attr(attribute),
                      oldIndex,
                      newIndex
                    )
                  );
                }
              }
            );
          });

        row.attr('data-row-index', newIndex);
        row.find('[data-composite-row-number]').first().text(newIndex);
        self._updateRowTitle(row);
        row.find('[data-composite-remove]').attr(
          'aria-label',
          row.find('[data-composite-remove]').attr('data-remove-label') + ' ' + newIndex
        );
      });
      this._emit('rows-reindexed', this._rows());
    },

    _updateRowTitle: function (row) {
      var field = row.find('[data-composite-title-field]').first().attr('data-composite-title-field');
      var value = field ? this._sourceValue(row, field) : '';
      var fallback = this.fieldLabel + ' ' + row.attr('data-row-index');
      row.find('[data-composite-row-title]').first().text(value || fallback);
    },

    _sourceValue: function (row, fieldName) {
      var inputs = row.find(':input[name$="-' + fieldName + '"]')
        .not('[data-composite-retained-value]');
      if (!inputs.length) return '';
      if (inputs.first().is(':checkbox, :radio')) {
        return inputs.filter(':checked').map(function () {
          return $(this).val();
        }).get();
      }
      return inputs.val();
    },

    _matches: function (actual, expected) {
      if ($.isArray(actual)) {
        return $.map(actual, String).indexOf(String(expected)) !== -1;
      }
      return String(actual || '') === String(expected);
    },

    _updateConditionals: function (row) {
      var self = this;
      row.find('[data-show-if-field]').each(function () {
        var wrapper = $(this);
        var actual = self._sourceValue(row, wrapper.attr('data-show-if-field'));
        var visible = self._matches(actual, wrapper.attr('data-show-if-value'));
        wrapper.prop('hidden', !visible).attr('aria-hidden', String(!visible));
        self._updateConditionalControls(wrapper, visible);
      });
    },

    _updateConditionalControls: function (wrapper, visible) {
      wrapper.find('[data-composite-retained-value]').remove();
      wrapper.find('input, select, textarea').each(function () {
        var input = $(this);
        var managed = 'data-composite-conditionally-disabled';
        if (visible) {
          if (input.is('[' + managed + ']')) {
            input.prop('disabled', false).removeAttr(managed);
          }
          return;
        }
        if (input.is(':disabled') && !input.is('[' + managed + ']')) return;
        input.prop('disabled', true).attr(managed, '');

        var name = input.attr('name');
        if (!name || input.is(':submit, :reset, :button, :file')) return;
        if (input.is(':checkbox, :radio') && !input.prop('checked')) return;
        var values = input.val();
        if (values == null) return;
        [].concat(values).forEach(function (value) {
          $('<input>', {type: 'hidden', name: name, value: value})
            .attr('data-composite-retained-value', '').appendTo(wrapper);
        });
      });
    },

    _initializeModules: function (row) {
      if (!window.ckan || !ckan.module) return;
      if (typeof ckan.module.initializeModules === 'function') {
        ckan.module.initializeModules(row);
        return;
      }
      if (typeof ckan.module.initializeElement === 'function') {
        row.find('[data-module]').each(function () {
          ckan.module.initializeElement(this);
        });
      }
    },

    _updateRemoveButtons: function () {
      var disable = this.isRequired && this._rows().length <= 1;
      this._rows().find('[data-composite-remove]')
        .prop('disabled', disable)
        .attr('aria-disabled', String(disable));
    },

    _emit: function (name, row) {
      this.el.trigger('auscope-composite:' + name, [{
        fieldName: this.fieldName,
        row: row,
        instance: this
      }]);
    }
  };
});
