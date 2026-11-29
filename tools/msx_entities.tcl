set throttle off
set power on
set save_settings_on_exit false
set ::frame_no 0
set ::log [open [file join $::env(ENT_OUT) initializations.tsv] w]
fconfigure $::log -translation lf
puts $::log "frame\tstage\tIX\tdeclared_type\trecord_hex"
flush $::log
set ::errors [open [file join $::env(ENT_OUT) runner.txt] w]
proc check_action {command} {
    if {[catch {uplevel #0 $command} e]} {puts $::errors "$e\n$::errorInfo";flush $::errors;exit}
}
proc record_init {} {
    set at [reg IX]
    puts $::log [format "%d\t%d\t%d\t%d\t%s" $::frame_no [peek $::stage_addr] $at [peek $::type_addr] [binary encode hex [debug read_block memory $at 64]]]
}
if {$::env(ENT_GAME) eq "gradius2"} {
    set ::stage_addr 0xE201
    set ::type_addr 0xE350
    debug set_bp 0x4DE2 {[reg IX] >= 0xE600 && [reg IX] < 0xE940} {check_action record_init}
} else {
    set ::stage_addr 0xE361
    set ::type_addr 0xE460
    debug set_bp 0x7744 {[peek 0xF0F1] == 1 && [reg IX] >= 0xE800 && [reg IX] < 0xEB00} {check_action record_init}
}
proc tick_entities {} {
    incr ::frame_no
    if {$::frame_no in {270 400}} {keymatrixdown 0 2; keymatrixdown 8 1}
    if {$::frame_no in {276 406}} {keymatrixup 0 2; keymatrixup 8 1}
    if {$::frame_no > 420} {
        if {$::frame_no % 8 == 0} {keymatrixdown 8 1}
        if {$::frame_no % 8 == 4} {keymatrixup 8 1}
    }
    if {$::frame_no % 600 == 0} {puts $::errors [format "frame %d" $::frame_no];flush $::errors;flush $::log}
    if {$::frame_no >= 12600} {close $::log;close $::errors;exit}
    after frame {check_action tick_entities}
}
after frame {check_action tick_entities}
after time 270 {puts $::errors "fim por tempo";close $::errors;close $::log;exit}
