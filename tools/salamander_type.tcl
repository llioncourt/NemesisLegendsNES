set power on
set throttle off
set save_settings_on_exit false
set ::attempt 0
proc choose_object {} {
    if {[peek 0xe200]!=5 || [peek 0x65bd]!=0x32 || [peek 0x65be]!=0x50} {return}
    set ::natural [reg A]
    incr ::attempt
    reg A $::env(ENT_TYPE)
}
proc sample_object {} {
    if {!$::attempt || [peek 0xe650]!=$::env(ENT_TYPE) || [peek 0x66be]!=0xcd} {return}
    set table [expr {0x6c5d+7*$::env(ENT_TYPE)}]
    set ix [reg IX]
    set file [open $::env(ENT_TRACE) w]
    fconfigure $file -translation lf
    puts $file [join [list $::attempt $::natural [peek 0xe301] $ix [peek 0xe651] [binary encode hex [debug read_block memory $table 7]] [binary encode hex [debug read_block memory $ix 64]]] "\t"]
    close $file
    exit
}
debug breakpoint create -address 0x65bd -command choose_object
debug breakpoint create -address 0x66be -command sample_object
foreach t {5 8 12 16} {after time $t {keymatrixdown 0 2;after time 0.15 {keymatrixup 0 2}}}
proc fire {} {keymatrixdown 8 1;after time 0.05 {keymatrixup 8 1};after time 0.1 fire}
after time 4 fire
after time 65 exit
