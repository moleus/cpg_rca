use strict;
use warnings;
use JSON::PP;
use List::Util qw(max);
use Time::HiRes qw(usleep);
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest);
use NamedLogs ();
use ReturnedValue qw(traces candidates);
use ReportedAction qw(messages coverage);

my ($root,$wave,$proof,$action)=@ARGV;
die "expected cache, intake and output path for witnesses" unless $proof && $wave=~/^(ninth|tenth)$/;
my $dir="whole/results/$wave";
my $pace=$ENV{ATLAS_PACE_MS}//0;
die "invalid pause" unless $pace=~/^\d+$/;
$ENV{GIT_NO_LAZY_FETCH}=1;
sub rows {
    my ($file)=@_;
    open my $h,'<',$file or die "$file $!";
    chomp(my $head=<$h>);
    my @cols=split /,/,$head;
    my %out;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "invalid $file" if /"/ || @cols!=@v || exists $out{$v[0]};
        my %r;
        @r{@cols}=@v;
        $out{$v[0]}=\%r;
    }
    close $h or die $!;
    return %out;
}
my %input=rows("results/$wave-pairs.csv");
my %ref=rows("$dir/prior-audit.csv");
my (%want,%trace,%labels,%done,%messages);
die "intake" unless keys(%input)==($wave eq 'ninth'?215:180) && keys(%ref)==keys(%input);
for my $k (sort keys %input) {
    die $k unless $k=~/^([A-Z0-9]+)-\d+$/ && $input{$k}{repo} eq $ref{$k}{repo};
    $want{$1}{$k}=1;
}
for my $project (sort keys %want) {
    my $ids=encode_json($want{$project});
    for my $p (sort glob("$root/$wave/jira/$project/*.json")) {
        open my $f,'-|','jq','-c','--argjson','ids',$ids,'.issues[] | select($ids[.key]) | [.key,.fields]', $p or die $!;
        while (<$f>) {
            my ($k,$r)=@{decode_json($_)};
            die "hash $k" if exists $trace{$k} || digest($r) ne $input{$k}{fields_sha256};
            $trace{$k}=[traces($r->{description})];
            $messages{$k}=messages($r->{description}) if $action;
        }
        close $f or die $!;
    }
}
die "observations" unless keys(%input)==keys(%trace);
open my $g,'-|','gzip','-dc',"$dir/targets.tsv.gz" or die $!;
die "target schema" unless <$g> eq "issue\tmethod\n";
while (<$g>) {
    chomp;
    my ($k,$method)=split /\t/;
    die $k unless exists $input{$k} && !$labels{$k}{$method}++;
}
close $g or die $!;
my @metrics=qw(initialized distance direct direct_distance stale stale_distance);
push @metrics,qw(literal words words_distance both) if $action;
open my $out,'>',$proof or die $!;
my $detail;
if ($action) {
    open $detail,'>',$action or die $!;
    print $detail join("\t",qw(issue method receiver literal prior_rank distance_rank target)),"\n";
}
print $out join("\t",qw(issue method receiver origin cache prior_rank distance_rank target)),"\n";
my @extra=$action?qw(messages literal_count word_count word_targets):();
print join(',',qw(issue repo primary unique outside pool mapped traces proposals cache proposed_targets cache_targets),@extra,@metrics),"\n";

sub propose {
    my ($case,$evidence,$rows)=@_;
    my (%files,%bonus,%sources);
    return {} unless @$evidence;
    for my $r (@$rows) {
        next unless $r->[0]=~/^\d+$/;
        my ($path,$l,$h,$n)=$r->[1]=~/^(.+\.java):(\d+)-(\d+) (.+)$/;
        die $r->[1] unless $path;
        push @{$files{$path}},[$l,$h,$n,$r->[1],$r->[2],$r->[4]];
    }
    for my $t (@$evidence) {
        my ($a,$b)=@$t;
        my @paths=grep {m{(?:^|/)\Q$a->[1]\E\.java$}} sort keys %files;
        next unless @paths==1;
        my $path=$paths[0];
        $sources{$path}//=NamedLogs::git("$root/$wave/$case->{repo}.git",'cat-file','blob',"$case->{parent}:$path");
        for my $m (candidates($sources{$path},$files{$path},$a,$b)) {
            $bonus{$m->[0]}=[$m->[1],$m->[2]];
        }
    }
    return \%bonus;
}
sub rank {
    my ($rows,$best,$i)=@_;
    return 0 unless defined $best;
    return scalar grep { $_->[$i]>=$best } @$rows;
}
sub evaluate {
    my ($k,$rows)=@_;
    my $r=$ref{$k};
    die $k if $done{$k}++ || @$rows!=$r->{pool} || !$r->{built};
    my $proposal=propose($input{$k},$trace{$k},$rows);
    my (%count,%idx,@scores,@hits);
    my (%byname,%matched);
    my ($raw,$correct)=(0,0);
    $count{$_->[1]}++ for @$rows;
    my ($n,$cache,$pos,$cpos)=(0)x4;
    for my $v (@$rows) {
        my (undef,$name,undef,$p,undef,$d)=@$v;
        $p=length($p)?0+$p:0;
        my $q=$p+($d>0?0.32/(3+$d):0);
        my $eligible=$count{$name}==1;
        my $direct=($eligible && exists $proposal->{$name})?1:0;
        my $stale=$direct ? $proposal->{$name}[1]:0;
        my $hit=$eligible && $labels{$k}{$name};
        $n+=$direct;
        $cache+=$stale;
        $pos+=$direct if $hit;
        $cpos+=$stale if $hit;
        $idx{$name}=@scores if $direct;
        push @hits,scalar @scores if $hit;
        push @scores,[$p,$q,$p+$direct,$q+$direct,$p+$stale,$q+$stale];
        if ($action) {
            my ($method)=$name=~/ (\S+)$/;
            my $match=0;
            if ($eligible && $v->[2] && !$v->[4] && $v->[0]=~/^\d+$/ && defined $method) {
                $match=$byname{$method}//=coverage($method,$messages{$k});
            }
            if ($match) {
                $matched{$name}=[$#scores,0+($match==2)];
                $raw+=($match==2);
                $correct++ if $hit;
            }
            push @{$scores[-1]},$p+($match==2),$p+($match>0),$q+($match>0),$q+($match>0 || $direct);
        }
    }
    my @ranks;
    for my $i (0..$#metrics) {
        my $best=max(map { $scores[$_][$i] } @hits);
        push @ranks,rank(\@scores,$best,$i);
    }
    die "mismatch $k @ranks" unless @hits==$r->{mapped} && $ranks[0]==$r->{initialized} && $ranks[1]==$r->{distance};
    for my $m (sort keys %idx) {
        my $j=$idx{$m};
        my @old=map { rank(\@scores,$scores[$j][$_],$_) } (0,1);
        print $out join("\t",$k,$m,$rows->[$j][5],@{$proposal->{$m}},@old,$labels{$k}{$m}//0),"\n";
    }
    for my $m (sort keys %matched) {
        my ($j,$plain)=@{$matched{$m}};
        my @old=map { rank(\@scores,$scores[$j][$_],$_) } (0,1);
        print $detail join("\t",$k,$m,$rows->[$j][5],$plain,@old,$labels{$k}{$m}//0),"\n";
    }
    my @text=$action?(scalar(@{$messages{$k}}),$raw,scalar(keys %matched),$correct):();
    print join(',',@$r{qw(issue repo primary unique outside pool mapped)},scalar(@{$trace{$k}}),$n,$cache,$pos,$cpos,@text,@ranks),"\n";
}
open my $h,'-|','xz','-dc',"$dir/methods.tsv.xz" or die $!;
die "method schema" unless <$h>=~/^issue\tid\tmethod\tproduction\tprior_score\tprior_role\tprior_values\tprior_receiver\t/;
my ($current,@batch);
while (<$h>) {
    usleep($pace*1000) if $pace && $.%1000==0;
    my ($k,$id,$m,$prod,$prior,$role,undef,$receiver)=split /\t/,$_,9;
    if (defined $current && $current ne $k) {
        evaluate($current,\@batch);
        @batch=();
    }
    $current=$k;
    push @batch,[$id,$m,$prod,$prior,$role,$receiver];
}
close $h or die $!;
evaluate($current,\@batch);
die "missing report" unless keys(%done)==keys(%input);
close $out or die $!;
close $detail or die $! if $action;
