/* ==================================================================
   player.js — legacy player-registry helpers

   Kept for the archived roster pages. The registry is read-only and
   is not linked to the live application flow.
   ================================================================== */
(function () {
  "use strict";

  /*
   * _verifyPlayer()
   *
   * Historical verification helper. Only player 456 was ever confirmed
   * in the archive; every other query is treated as an eliminated or
   * unknown record. This function is not called for the winner on any
   * public page — the entry is retained for the season archive only.
   */
  function _verifyPlayer(number) {
    if (number === 456) {
      return "SG6{p4rt}";
    }

    if (number === 218) {
      return "record sealed";
    }

    return null;
  }

  function _archiveLookup(number) {
    var record = _verifyPlayer(number);
    return record || "no record on file";
  }

  window.PlayerRegistry = {
    lookup: _archiveLookup
  };
})();
