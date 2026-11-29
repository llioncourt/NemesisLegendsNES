set ::signallog [open [file join $::env(VRAM_SALIDA) signals.tsv] w]
fconfigure $::signallog -buffering line
puts $::signallog "frame\tstage\tboss\tcalled_pc\toriginal_driver_pc\tHP_byte"
set ::last_kind -1
set ::ready_at 0
set ::given 0
proc finish_encounter {} {
    if {![info exists ::nf] || [peek 0xe361]!=$::env(TARGET_STAGE) || [peek 0xe300]!=5} {return}
    set kind [peek 0xe440]
    if {$kind==0 || $kind==255} {return}
    if {$::last_kind!=$kind} {set ::last_kind $kind;set ::ready_at [expr {$::nf+1440}];set ::given 0}
    if {!$::given && $::nf>=$::ready_at} {
        puts $::signallog "$::nf\t[peek 0xe361]\t$kind\t0xa0d1\t0x9d97\t[peek 0xec12]"
        set ::given 1
        reg PC 0xa0d1
    }
}
debug breakpoint create -address 0x9d97 -condition {[peek 0xf0f2]==4 && [peek 0xf0f3]==5 && [peek 0xa0d1]==0xcd && [peek 0xa0d4]==0xaf} -command finish_encounter

set ::native_log [open [file join $::env(VRAM_SALIDA) native-states.tsv] w]
fconfigure $::native_log -buffering line
puts $::native_log "frame\tpc\tstep\tcount\ttimer\tboss\tdone"
array set ::old_native {}
proc mark_native {pc} {
    if {[peek 0xe361]!=4} {return}
    set v [list [peek 0xe365] [peek 0xe37c] [peek 0xe402] [peek 0xe440] [peek 0xe442]]
    if {![info exists ::old_native($pc)] || $v ne $::old_native($pc)} {
        set ::old_native($pc) $v
        puts $::native_log "$::nf\t$pc\t[join $v \t]"
    }
}
foreach address {0x6233 0x623d 0x6247 0x6259 0x6264 0x626c 0x6140} {
    debug breakpoint create -address $address -condition {[peek 0xf0f1]==1} -command [list mark_native $address]
}

# A porta de tempo entre os encontros também é exercitada no ponto de consumo.
# O índice de chefe e os quatro destinos continuam a ser lidos da tabela 6243.
set ::gatelog [open [file join $::env(VRAM_SALIDA) gates.tsv] w]
fconfigure $::gatelog -buffering line
puts $::gatelog "frame\tpc\tselector\tprior_timer\tnew_timer"
array set ::handled {}
proc pass_native_gate {pc} {
    if {[peek 0xe361]!=4 || [peek 0xe300]!=5 || [peek 0xe440]!=0} {return}
    set idx [peek 0xe37c]
    if {$idx<1 || $idx>4 || [info exists ::handled($idx,$pc)]} {return}
    puts $::gatelog "$::nf\t$pc\t$idx\t[peek 0xe402]\t1"
    poke 0xe402 1
    set ::handled($idx,$pc) 1
}
foreach gate {0x6231 0x626f} {
    debug breakpoint create -address $gate -condition {[peek 0xf0f1]==1 && [peek [reg PC]]==0x35} -command [list pass_native_gate $gate]
}
