set ::signallog [open [file join $::env(VRAM_SALIDA) signals.tsv] w]
fconfigure $::signallog -buffering line
puts $::signallog "frame\tstage\tboss\tconsumer_pc\toriginal_value\tnew_value"
set ::last_kind -1
set ::ready_at 0
set ::given 0
proc report_boss_flag {pc} {
    if {![info exists ::nf] || [peek 0xe361]!=$::env(TARGET_STAGE) || [peek 0xe300]!=5} {return}
    set kind [peek 0xe440]
    if {$kind==0 || $kind==255} {return}
    if {$::last_kind!=$kind} {set ::last_kind $kind;set ::ready_at [expr {$::nf+1440}]; set ::given 0}
    if {!$::given && $::nf>=$::ready_at} {
        set was [peek 0xe442]
        puts $::signallog "$::nf\t[peek 0xe361]\t$kind\t$pc\t$was\t1"
        poke 0xe442 1
        set ::given 1
    }
}
foreach addr {0x6134 0x6247} {
    debug breakpoint create -address $addr -condition {[peek 0xf0f1]==1} -command [list report_boss_flag $addr]
}
