use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use ShortOwner qw(templates owners);
use AtlasTables qw(rows index_by);
use List::Util qw(sum);

my $stub = 'logInfo(ctx, "Executing goals \'" + goals + "\'...");';
my $site = templates("void run() {\r\n$stub\r\n}");
is_deeply($site,[[2,'INFO',"Executing goals '","'..."]],'two words and literal punctuation');
is_deeply(templates('log.info("one " + x + "...");'),[],'one word');
is_deeply(templates('log.info("one more task " + x + "...");'),[],'three words');
is_deeply(templates("// $stub"),[],'commented line');
my $r = {production=>1,id=>15,all_role=>0};
my $tpl = [@{$site->[0]}[1..3],$r];
my $s = {first=>$tpl};
my $msg = "[INFO] Executing goals 'run'...";
my $two = [$msg,$msg];
is_deeply([owners($s,$two)],[{15=>$r},2,1,0],'repeated events identify one method');
for my $negative ("[WARN] INFO $msg", "[INFO] Executing goals 'run'", "[INFO] '... Executing goals 'run'",
        "[INFO] Executing goals ''...", "[INFO] Executing goals 'run'ABC") {
    is_deeply([owners($s,[$negative])],[{},0,0,0],'require severity, order, value and suffix');
}
is_deeply([owners({%$s,other=>$tpl},[$msg])],[{},1,2,1],'two compatible sites');
is_deeply([owners({first=>[@$tpl[0..2],undef]},[$msg])],[{},1,1,1],'uncertain method');
{
    local $r->{production} = 0;
    is_deeply([owners($s,[$msg])],[{},1,1,0],'test-only');
}
{
    local $r->{all_role} = 1;
    is_deeply([owners($s,[$msg])],[{},1,1,0],'already recognized');
}

my @rows = rows('results/short-owner.csv');
my $old = index_by('results/failed-cases.csv','issue');
my ($gold) = grep { $_->{issue} eq 'MRELEASE-618' && $_->{view} eq 'all' } rows('whole/results/logger/targets.csv');
is(scalar @rows,5,'reviewed reports');
my @totals = (717,5452,275,5,4,3,0,3,1,20,12,2);
for my $col (qw(paths pool logs templates events matched_sites ambiguous new_owners edited_owners swaps swap_promotions swap_edited)) {
    is(sum(map {$_->{$col}} @rows),shift @totals,$col);
}
for my $row (@rows) {
    my $k = $row->{issue};
    is($row->{prior},$old->{$k}{initial},"$k baseline");
    is($row->{priority},$k eq 'MRELEASE-618' ? 1 : $row->{prior},"$k priority");
    if ($k eq 'MRELEASE-618') {
        like($row->{site},qr{AbstractRunGoalsPhase\.java:71$},'source location');
        is($row->{owner},$gold->{method},'edited method emits both messages');
        is_deeply([@$gold{qw(role expr off_deep_receiver on_deep_receiver on_deep_bothcall)}],
            [0,48,-1,-1,2],'logger switch did not recover this root');
    }
}
if ($ENV{TWELFTH_INPUTS}) {
    open my $h,'-|',$^X,"$FindBin::Bin/short_owner.pl",$ENV{TWELFTH_INPUTS} or die $!;
    open my $f,'<','results/short-owner.csv' or die $!;
    is_deeply([<$h>],[<$f>],'manifests, source contents and log replay');
    close $h or die $?;
}
done_testing;
