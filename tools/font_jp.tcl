set throttle off
set power on
set root $::env(GLYPH_OUTPUT)
set profile $::env(GLYPH_PROFILE)
set ::qualified 0
set ::selection_log [open [file join $root selection.txt] w]
debug set_bp 0x8044 {[peek 0xF0F2] == 10 && ([reg B] & 0xf0) == 0x20} {
    set original [reg B]
    if {$::profile == 2} {reg B [expr {($original & 0xf0) | 2}]}
    puts $::selection_log [format "bank=%d pc=%04X original_B=%02X experiment_B=%02X" [peek 0xF0F2] [reg PC] $original [reg B]]
    flush $::selection_log
    set ::qualified 1
}
debug set_bp 0x80A6 {$::qualified && [peek 0xF0F2] == 10} {
    set buf [open [file join $::root vram.bin] wb]
    fconfigure $buf -translation binary
    puts -nonewline $buf [debug read_block VRAM 0 16384]
    close $buf
    puts $::selection_log [format "bank=%d pc=%04X pattern_base=%04X" [peek 0xF0F2] [reg PC] [peek16 0xF010]]
    close $::selection_log
    exit
}
after time 150 {exit}
