use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
require "$FindBin::Bin/first_exit.pl";
chdir "$FindBin::Bin/.." or die $!;

my $a={owner=>1,edge=>'argument',argument_site=>17,parallels=>1};
my $p={owner=>2,op=>'parameter'};
is_deeply([crossing([$a,$p],1)],[0,'argument',1,2,'argument',17]);
my $result={owner=>1,op=>'result',edge=>'return'};
my $c={owner=>3,op=>'call',call=>'source',id=>19,edge=>'assign'};
is_deeply([crossing([$result,$c],1)],[0,'return',1,3,'return',19]);
my $w={owner=>0,op=>'write',edge=>'store',decl=>7,kind=>'static',name=>'v',line=>1};
my $s={owner=>0,op=>'static',id=>7,edge=>'load'};
my $r={owner=>3,op=>'read',decl=>7,kind=>'static',name=>'v',line=>2};
is_deeply([crossing([$result,{%$c,owner=>0},$w,$s,$r],1)],[0,'return',4,3,'static',7]);
my $i=[{%$w,owner=>1,kind=>'instance'},{%$s,op=>'instance'},{%$r,kind=>'instance'}];
is_deeply([crossing($i,1)],[0,'store',2,3,'instance',7]);
my $l=[{owner=>1,op=>'local',id=>7,edge=>'use',name=>'v',line=>1},{%$r,kind=>'local'}];
is_deeply([crossing($l,1)],[0,'use',1,3,'local',7]);
for my $t ([$i,2,decl=>6,qr/unbound/],[$i,1,id=>3,qr/different field/],
        [$l,1,name=>'y',qr/unbound/],[$l,1,owner=>1,qr/no other/],
        [[$a,$p],0,parallels=>2,qr/invocation/],[[$a,$p],0,argument_site=>0,qr/invocation/],
        [[$result,$c],1,call=>'uncertain',qr/result/]) {
    my ($path,$j,$key,$bad,$reason)=@$t;
    local $path->[$j]{$key}=$bad;
    eval { crossing($path,1) };
    like($@,$reason);
}
my $summary=index_by('results/first-exit-summary.csv',qw(group mode channel check));
for my $t ([all=>'receiver',850,389,358,125,174,58,21,11,0],
           [all=>'values',850,366,337,124,147,49,21,11,0],
           [strict=>'receiver',239,129,121,34,41,10,2,0,0],
           [trace_free=>'receiver',236,127,119,33,40,10,2,0,0]) {
    my ($g,$m,@expected)=@$t;
    my @tests=qw(all reached bound_no_static local_or_param_no_field compatible changed field_free observed adjacent);
    is_deeply([map {0+$summary->{"$g/$m/any/$_"}{edits}} @tests],\@expected,"$g $m");
}
my @rows=rows('results/first-exit.csv');
my @hits=grep {$_->{mode} eq 'receiver' && $_->{compatible} && $_->{first_old} &&
    !$_->{instance} && !$_->{static} && !$_->{unbound} && ($_->{frame_line} || $_->{log_sink})} @rows;
is(scalar @hits,11);
is_deeply([grep {$_->{issue} ne 'FLINK-26616' || $_->{channel} ne 'argument' ||
    $_->{control} || $_->{receiver} || $_->{unresolved}} @hits],[]);
my (%plain,%stamp,%sites,%total);
for my $v (rows('results/frame-links.tsv')) {
    if ($v->{format} eq 'plain') {
        $plain{$v->{issue}}++;
    } else {
        $stamp{$v->{issue}}++;
        $sites{join('/',@$v{qw(issue stem method line callee)})}++;
    }
    $total{$v->{format}}+=$v->{count};
}
is_deeply([scalar(keys %plain),scalar(keys %stamp),scalar(keys %sites)],[143,18,574]);
is_deeply(\%total,{plain=>3657,stamped=>669});
is_deeply([grep {$plain{$_}} keys %stamp],[]);
my %flags=map {$_->{issue}=>$_->{strict}} @rows;
is_deeply([grep {$flags{$_}} keys %stamp],[]);
my @ends=rows('results/endpoint-callers.csv');
is(scalar @ends,42);
my @both=grep {$_->{stem_match} ne ''} @ends;
is(scalar @both,13);
is_deeply([grep {$_->{stem_match}} @both],[]);
is(scalar(grep {$_->{issue} eq 'FLINK-26616' && $_->{stamped} && $_->{endpoint_id}==1576620 &&
    $_->{endpoint_line}==137 && $_->{caller_stems}==1} @both),11);
my @patch=rows('results/frame-patches.csv');
is(scalar @patch,271);
my @checked=grep {$_->{assessed}} @patch;
is(scalar @checked,265);
my @diff=grep {$_->{excluded_edit}} @checked;
is(scalar @diff,6);
is_deeply([grep {$_->{strict} || $_->{excluded_edit}!=$_->{test_tree}} @diff],[]);
is_deeply([grep {$_->{production_unlabelled} || $_->{touched}!=$_->{labelled_edit}+$_->{excluded_edit} ||
    $_->{production}+$_->{excluded}!=$_->{unique} || $_->{unique}>$_->{frames}} @checked],[]);
is_deeply([grep {!$_->{assessed} && length($_->{touched})} @patch],[]);
done_testing;
