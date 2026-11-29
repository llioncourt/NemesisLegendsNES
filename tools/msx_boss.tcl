source $::env(BASE_SCRIPT)
source $::env(GUARD_SCRIPT)
set ::armed 0
set ::injected 0
set ::video_channel ""
proc frame_boss {i} {
    puts -nonewline $::video_channel [debug read_block VRAM 0 16384]
    for {set r 0} {$r<8} {incr r} {puts -nonewline $::video_channel [binary format c [debug read "VDP regs" $r]]}
    puts -nonewline $::video_channel [format %8.3f [machine_info time]]
    if {$i<149} {after frame [list frame_boss [expr {$i+1}]]} else {close $::video_channel}
}
proc inject_boss {} {
    if {$::injected || [debug read memory 0xe301] != $::env(BOSS_STAGE)} {return}
    if {[debug read memory 0xe200] != 5} {return}
    if {[debug read memory 0x8510]!=0x3a || [debug read memory 0x8511]!=1 || [debug read memory 0x8512]!=0xe3} {return}
    if {$::armed == 0} {set ::armed [machine_info time];return}
    if {[machine_info time]-$::armed<1.3} {return}
    set ::injected 1
    set f [open [file join $::SALIDA probe.tsv] w]
    puts $f "time\tstage\tboss\tcaller_pc\tentry_pc"
    puts $f "[machine_info time]\t[debug read memory 0xe301]\t$::env(BOSS_ID)\t[reg PC]\t0x8593"
    close $f
    reg L $::env(BOSS_ID)
    reg PC 0x8593
    foreach n {1 2 3 5 8 12 17} {after time $n [list vuelca "boss-$n"]}
    after time 2 {
        set ::video_channel [open [file join $::SALIDA boss-frames.bin] wb]
        fconfigure $::video_channel -translation binary
        frame_boss 0
    }
    after time 18 exit
}
debug breakpoint create -address 0x8510 -command inject_boss
