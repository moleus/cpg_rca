use strict;
use warnings;
use Digest::SHA qw(sha256_hex);
my $cache=shift;
my $full=shift;
die if @ARGV || (defined $full && $full!~/^(?:zookeeper|flink|original)$/);
sub read_table {
    my ($path,$use)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $hdr=<$h>);
    my @cols=split /,/,$hdr;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @cols==@v && !/"/;
        my %r;
        @r{@cols}=@v;
        $use->(\%r);
    }
}
my (%cases,%mechanism,%stage,%patch,%inventory,%built);
read_table('results/original-pairs.csv',sub {
    my $r=shift;
    die $r->{issue} if exists $cases{$r->{issue}};
    $cases{$r->{issue}}=$r;
});
die unless keys %cases==271;
for my $file (['original-reviews.csv',\%mechanism],['results/stages-study.csv',\%stage],['results/changes-dev.csv',\%patch]) {
    my ($path,$rows)=@$file;
    read_table($path,sub {
        my $r=shift;
        my $k=$r->{issue};
        die $k if $rows==\%mechanism && (!$cases{$k} || !$cases{$k}{strict});
        return unless exists $cases{$k};
        die $k if exists $rows->{$k};
        $rows->{$k}=$r;
    });
}
die unless keys(%stage)==271 && keys(%patch)==271 && keys(%mechanism)==60;
read_table('results/variable-audit.csv',sub {
    my $r=shift;
    my ($k,$mode)=@$r{qw(issue mode)};
    die $k unless $cases{$k} && !exists $inventory{$k}{$mode} && $r->{gold}==$cases{$k}{gold} && $r->{strict}==$cases{$k}{strict};
    $inventory{$k}{$mode}=$r;
});
my @measure=qw(parsed methods boundMethods nodes edges decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess siteSource siteOther siteUncertain unvisitedSites in_tree unique with_expr off_mapped prior_off);
my @routes=qw(values receiver exact deep_receiver bothcall deep_bothcall);
if ($full) {
    read_table("whole/results/original/$full-cases.csv",sub {
        my $r=shift;
        my $k=$r->{issue};
        die $k unless exists $cases{$k} && !exists $built{$k} && ($full eq 'original' || $r->{repo} eq $full);
        for my $c (keys %{$cases{$k}}) { die "$k $c" unless $r->{$c} eq $cases{$k}{$c} }
        die "$k union" unless $r->{in_tree}<=$r->{gold} && $r->{unique}<=$r->{in_tree} &&
            $r->{with_expr}<=$r->{unique} && $r->{off_mapped}<=$r->{off_root};
        for my $m (@routes) {
            my ($n,$d,$b,$t,$p)=map {$r->{$m.'_'.$_}} qw(targets best before through pool);
            die "$k $m" unless defined $p && $n<=$r->{off_mapped} && $t<=$p &&
                (($n>0 && $d>0 && $b<$t) || (!$n && $d==-1 && !$t && !$b));
        }
        $built{$k}=$r;
    });
    die $full unless keys(%built)==($full eq 'original' ? 271:$full eq 'flink' ? 231:40);
}
my @old=qw(prior retrieved complete_pool sliced producers substantive_display);
my @modes=qw(blind ranked assisted);
my @partial=qw(mapped all_targets);
my @header=(qw(issue repo hypothesis mechanism gold changed),@old,map {my $m=$_; map {"$m.$_"} @partial} @modes);
if ($full) {
    push @header,@measure,map {my $m=$_; map {"$m.$_"} qw(targets through hit)} @routes;
}
print join(',',@header),"\n";
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
$ENV{GIT_NO_LAZY_FETCH}=1;
for my $k (sort keys %cases) {
    my ($p,$s,$r,$v)=($cases{$k},$stage{$k},$patch{$k},$inventory{$k});
    die $k unless $p->{gold}==$s->{gold} && $p->{strict}==$s->{strict} && $p->{repo} eq $s->{repo}
        && $p->{repo} eq $r->{repo} && $r->{hypothesis} eq $s->{hypothesis} && keys(%$v)==3;
    next unless $p->{strict};
    next if $full && !$built{$k};
    die $k unless $p->{off_root}==$p->{gold} && $p->{scope} eq 'remote' && $r->{patch_sha256}=~/^[0-9a-f]{64}$/;
    if (defined $cache && $cache ne '-') {
        open my $git,'-|','git','-C',"$cache/$p->{repo}.git",'diff','--no-ext-diff','--no-renames',
            '--diff-filter=M','-U0',$p->{parent},$p->{fix},'--','*.java' or die $!;
        local $/;
        my $bytes=<$git>;
        close $git or die $k;
        die "$k patch" unless sha256_hex($bytes) eq $r->{patch_sha256};
    }
    my @row=($k,$p->{repo},$s->{hypothesis},$mechanism{$k}{mechanism},@$s{qw(gold changed)},@$s{@old},map {@{$v->{$_}}{@partial}} @modes);
    if ($full) {
        my $g=$built{$k};
        push @row,@$g{@measure};
        for my $m (@routes) {
            my ($n,$t)=@$g{$m.'_targets',$m.'_through'};
            push @row,$n,$t,($n && $t<=10 ? 1:0);
        }
    }
    die $k if @row!=@header || grep {!defined} @row;
    print join(',',@row),"\n";
}
