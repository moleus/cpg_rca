use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use Digest::SHA qw(sha1_hex);

my $dir=shift or die 'expected intake 19 mirrors';
my $pair=index_by('results/nineteenth-pairs.csv','issue')->{'TRAFODION-5'};
my $file='core/sql/sqlshare/CatSQLShare.cpp';
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my @git=('git','-C',"$dir/trafodion.git");
sub git {
    open my $h,'-|',@git,@_ or die $!;
    local $/;
    my $b=<$h>;
    close $h or die "git @_";
    return $b;
}
print join(',',qw(version blob function start high_decl guard node_decl thread_decl call_first call_last failure_node failure_thread node_path thread_path shift store return)),"\n";
my %blobs=(parent=>'8e2ad152a030d82719ef3700492ae3d9420d9129',fix=>'ce91760e0fe0435139c27fdb17e6d40e7264ebb8');
for my $version (qw(parent fix)) {
    my $blob=$blobs{$version};
    die 'path' unless git('rev-parse',"$pair->{$version}:$file") eq "$blob\n";
    my $data=git('cat-file','blob',$blob);
    die 'content' unless sha1_hex("blob ".length($data)."\0".$data) eq $blob;
    my @lines=('',split /\n/,$data);
    for (@lines) {
        s{//.*}{};
        s/\s+//g;
    }
    for my $fn (qw(generateUniqueValue generateUniqueValueFast)) {
        my $fast=$fn=~/Fast$/;
        my $init=$fn.($fast?'()':'(void)');
        my @start=grep {$lines[$_] eq $init} 1..$#lines;
        die 'function' unless @start==1;
        my $start=$start[0];
        my $end=$start;
        die 'body' unless $lines[++$end] eq '{';
        my $level=1;
        while ($level) {
            die 'unclosed' if ++$end>$#lines;
            $level+=($lines[$end]=~tr/{//)-($lines[$end]=~tr/}//);
        }
        my $one=sub {
            my @n=grep {$lines[$_] eq $_[0]} $start..$end;
            die "$fn $_[0] ".scalar(@n) unless @n==1;
            return $n[0];
        };
        my $high=$one->('staticTHREAD_P'.($fast?'Int64':'SQLShareInt64').'highOrderBits=-1;');
        my $guard=$one->('if(highOrderBits==-1)');
        my $node=$one->('Int32monNodeId=-1;');
        my $thread=$one->('ThreadIdlnxOsTid=-1;');
        my $call=$one->('rtnCode=msg_mon_get_my_info(&monNodeId,');
        my $last=$one->('&lnxOsTid);');
        my $err=$one->('if(rtnCode!=XZFIL_ERR_OK)');
        my $fail_node=$one->('monNodeId='.($version eq 'fix'?255:127).';');
        my $fail_thread=$version eq 'fix' || $fast ? $one->('lnxOsTid=1;') : 0;
        die 'failure' unless $fail_thread || $one->('monProcessId=1;')==$fail_node+1;
        my (@node,@thread);
        if ($version eq 'parent') {
            @node=($one->('highOrderBits=(monNodeId<<8);'),$one->('highOrderBits=highOrderBits+pidBits;'));
            @thread=($one->('Int64pidBits=lnxOsTid;'),$one->('pidBits=pidBits&255;'),$node[-1]);
        } else {
            @node=($one->('highOrderBits=(monNodeId&0x3fff)^(lnxOsTid&0x3fff);'));
            @thread=@node;
        }
        my $shift=$one->('highOrderBits=highOrderBits<<49;');
        my (@store,$return);
        if ($fast) {
            @store=($one->('uniqueValue=highOrderBits+currentTime;'));
            $return=$one->('returnuniqueValue;');
        } else {
            $one->('staticSQLShareInt64lastGeneratedUID=-1;');
            @store=($one->('lastGeneratedUID=highOrderBits+tempValue+1;'),
                    $one->('lastGeneratedUID=highOrderBits+tempValue;'),
                    $one->('SQLShareInt64tempLastGeneratedUID=lastGeneratedUID;'));
            $return=$one->('returntempLastGeneratedUID;');
        }
        for my $path (\@node,\@thread) {
            my @steps=($start,$high,$guard,$node,$thread,$call,$last,$err,$fail_node,($fail_thread||()),@$path,$shift,@store,$return,$end);
            die 'order' if grep {$steps[$_] <= $steps[$_-1]} 1..$#steps;
        }
        print join(',',$version,$blob,$fn,$start,$high,$guard,$node,$thread,$call,$last,$fail_node,$fail_thread,
            join(' ',@node),join(' ',@thread),$shift,join(' ',@store),$return),"\n";
    }
}
