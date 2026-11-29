set throttle off
set save_settings_on_exit false
set destination $::env(N2_CHECK)
set phase launch
set counter 0
set frame 0
set evidence [open [file join $destination limites.tsv] w]
fconfigure $evidence -buffering line
puts $evidence "kind\tstage\tinput\tauxiliary\tresult\tother\tpc"
proc word_at {p} {expr {[peek $p]+256*[peek [expr {$p+1}]]}}
proc next_flow {} {
    if {$::counter>=2048} {set ::counter 0;set ::phase return;next_return;return}
    set st [expr {$::counter/256}];set loop [expr {$::counter%256}]
    poke 0xe20a $loop;reg A $st;reg SP 0xd6e0;reg PC 0xd700
}
proc flow_return {} {
    if {$::phase ne "flow"} {return}
    puts $::evidence "flow\t[expr {$::counter/256}]\t[expr {$::counter%256}]\t0\t[reg A]\t[peek 0xe20a]\t31833"
    incr ::counter;next_flow
}
proc next_return {} {
    if {$::counter>=64} {set ::counter 0;set ::phase music;next_music;return}
    set st [expr {8+$::counter/16}];set saved [expr {($::counter/2)%8}]
    poke 0xe201 $st;poke 0xe22a $saved;poke 0xe20a [expr {$::counter%2}];reg PC 0x60fd
}
proc next_music {} {
    if {$::counter>=[llength $::testcases]} {set ::phase done;close $::evidence;exit;return}
    lassign [lindex $::testcases $::counter] s c
    poke 0xe201 $s;poke 0xe203 [expr {$c&255}];poke 0xe204 [expr {$c>>8}];reg SP 0xd6e0;reg PC 0x7cb4
}
proc music_done {pc equality} {
    if {$::phase ne "music"} {return}
    lassign [lindex $::testcases $::counter] s c
    set cmd [expr {$equality?241:[peek [reg BC]]}]
    puts $::evidence "music\t$s\t$c\t[reg DE]\t$cmd\t[reg BC]\t$pc"
    incr ::counter;next_music
}
proc begin_or_return {} {
    if {$::phase eq "return"} {
        puts $::evidence "return\t[expr {8+$::counter/16}]\t[expr {($::counter/2)%8}]\t[expr {$::counter%2}]\t[peek 0xe201]\t[peek 0xe20a]\t24872"
        incr ::counter;next_return;return
    }
    if {$::phase ne "launch"} {return}
    set ::testcases {}
    for {set s 0} {$s<12} {incr s} {
        set ptr [word_at [expr {0x7ce6+2*$s}]]
        set cases {0}
        for {set n 0} {$n<12} {incr n} {
            set bound [word_at $ptr]
            foreach k {-1 0 1} {
                set pos [expr {$bound+$k}];if {$pos>=0 && $pos<=65535} {lappend cases $pos}
            }
            if {$bound==65535} {break};incr ptr 3
        }
        foreach c [lsort -integer -unique $cases] {lappend ::testcases [list $s $c]}
    }
    # DI; CALL 7C59; NOP. A área de teste e a pilha ficam em RAM deste ensaio isolado.
    foreach {addr byte} {0xd700 0xf3 0xd701 0xcd 0xd702 0x59 0xd703 0x7c 0xd704 0x00} {poke $addr $byte}
    set ::phase flow;next_flow
}
debug breakpoint create -address 0x6128 -condition {[peek 0x6128]==0xcd && [peek 0x6129]==0x96 && [peek 0x612a]==0x43} -command begin_or_return
debug breakpoint create -address 0xd704 -command flow_return
debug breakpoint create -address 0x7cd0 -command {music_done 31952 0}
debug breakpoint create -address 0x7ce1 -command {music_done 31969 1}
proc tick {} {
    incr ::frame
    if {$::frame>350 && $::frame%24==0} {keymatrixdown 8 1;keymatrixdown 0 2}
    if {$::frame>350 && $::frame%24==4} {keymatrixup 8 1;keymatrixup 0 2}
    if {$::frame>4000} {close $::evidence;exit}
    after frame tick
}
after frame tick
