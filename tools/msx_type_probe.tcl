set power on
set throttle off
set save_settings_on_exit false
set ::source_type -1
set ::attempts 0
set ::desired $::env(ENT_TYPE)
set ::frame_no 0
set ::g2 [expr {$::env(ENT_GAME) eq "gradius2"}]
set ::pickpc [expr {$::g2 ? 0x4D1E : 0x7678}]
set ::afterpc [expr {$::g2 ? 0x4DE2 : 0x7744}]
set ::kind_addr [expr {$::g2 ? 0xE350 : 0xE460}]
proc choose_type {} {
    set ::source_type [reg A]
    incr ::attempts
    reg A $::desired
}
proc end_probe {} {
    set q [open $::env(ENT_TRACE) w]
    fconfigure $q -translation lf
    puts $q [join [list $::frame_no $::attempts $::source_type $::desired [reg PC] [reg IX] [binary encode hex [debug read_block memory [reg IX] 64]]] "\t"]
    close $q
    exit
}
debug set_bp $::pickpc {$::g2 || [peek 0xF0F1]==1} {choose_type}
debug set_bp $::afterpc {$::source_type>=0 && [peek $::kind_addr]==$::desired && ($::g2 || [peek 0xF0F1]==1)} {end_probe}
proc inputs {} {
    incr ::frame_no
    if {$::frame_no in {270 400}} {keymatrixdown 0 2;keymatrixdown 8 1}
    if {$::frame_no in {276 406}} {keymatrixup 0 2;keymatrixup 8 1}
    if {$::frame_no>420 && $::frame_no%8==0} {keymatrixdown 8 1}
    if {$::frame_no>420 && $::frame_no%8==4} {keymatrixup 8 1}
    if {$::frame_no==2100} {
        set q [open $::env(ENT_TRACE) w];fconfigure $q -translation lf
        puts $q [join [list $::frame_no $::attempts $::source_type $::desired -1 0 "-"] "\t"]
        close $q;exit
    }
    after frame inputs
}
after frame inputs
